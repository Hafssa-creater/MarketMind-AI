"""Fine-tuning DistilBERT pour la pertinence requête-produit (ESCI)."""
import argparse
import json
from time import perf_counter

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader
from sklearn.metrics import accuracy_score, f1_score, classification_report, confusion_matrix
from transformers import AutoTokenizer, AutoModelForSequenceClassification, DataCollatorWithPadding, set_seed

from train_customer_baselines import ROOT, SEED, LABELS, load_b1

MODEL_ID = "distilbert/distilbert-base-uncased"
MAX_LENGTH = 128
EPOCHS = 2
BATCH_SIZE = 8
LEARNING_RATE = 2e-5
LABEL_TO_ID = {label: i for i, label in enumerate(LABELS)}


def make_loader(frame, tokenizer, shuffle=False):
    # Encoder ensemble la requête et le produit, avec séparateurs du tokenizer.
    products = (frame["title"] + " " + frame["description"].fillna("")).tolist()
    encoded = tokenizer(
        frame["query"].tolist(), products,
        truncation="only_second", max_length=MAX_LENGTH
    )
    encoded["labels"] = [LABEL_TO_ID[label] for label in frame["label"]]
    examples = [
        {key: values[i] for key, values in encoded.items()}
        for i in range(len(frame))
    ]
    # Padding dynamique : limiter le coût mémoire sur le GPU local.
    return DataLoader(
        examples, batch_size=BATCH_SIZE, shuffle=shuffle,
        collate_fn=DataCollatorWithPadding(tokenizer),
        generator=torch.Generator().manual_seed(SEED)
    )


def evaluate(model, loader, device):
    model.eval()
    truth, predictions = [], []
    with torch.inference_mode():
        for batch in loader:
            labels = batch.pop("labels")
            logits = model(**{key: value.to(device) for key, value in batch.items()}).logits
            truth.extend(labels.tolist())
            predictions.extend(logits.argmax(dim=1).cpu().tolist())
    ids = list(range(len(LABELS)))
    return {
        "accuracy": float(accuracy_score(truth, predictions)),
        "macro_f1": float(f1_score(truth, predictions, labels=ids, average="macro", zero_division=0)),
        "classification_report": classification_report(
            truth, predictions, labels=ids, target_names=LABELS, output_dict=True, zero_division=0
        ),
        "confusion_matrix": confusion_matrix(truth, predictions, labels=ids).tolist()
    }


def train(go_ref):
    set_seed(SEED)
    if not torch.cuda.is_available():
        raise SystemExit("CUDA indisponible : utiliser le GPU Colab avant de lancer le fine-tuning.")
    device = torch.device("cuda")
    data, digest = load_b1()
    train_data = data[data["split"] == "train"]
    val_data = data[data["split"] == "val"]

    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(
        MODEL_ID, local_files_only=True, num_labels=len(LABELS),
        id2label=dict(enumerate(LABELS)), label2id=LABEL_TO_ID
    ).to(device)

    train_loader = make_loader(train_data, tokenizer, shuffle=True)
    val_loader = make_loader(val_data, tokenizer)
    # Pondération inverse des fréquences du train (comme les modèles classiques).
    counts = train_data["label"].value_counts().reindex(LABELS).to_numpy()
    weights = torch.tensor(len(train_data) / (len(LABELS) * counts),
                           dtype=torch.float32, device=device)
    criterion = nn.CrossEntropyLoss(weight=weights)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=0.01)
    output = ROOT / "models/customer/distilbert_esci"
    output.mkdir(parents=True, exist_ok=True)

    print("GPU :", torch.cuda.get_device_name(0), flush=True)
    print("Train :", len(train_data), "| Validation :", len(val_data), flush=True)
    print("Batch :", BATCH_SIZE, "| Epochs :", EPOCHS, "| Tokens max :", MAX_LENGTH, flush=True)
    history = []
    best_f1 = -1.0
    best_epoch = None
    start = perf_counter()
    for epoch in range(1, EPOCHS + 1):
        model.train()
        running_loss = 0.0
        for step, batch in enumerate(train_loader, 1):
            labels = batch.pop("labels").to(device)
            inputs = {key: value.to(device) for key, value in batch.items()}
            optimizer.zero_grad(set_to_none=True)
            logits = model(**inputs).logits
            loss = criterion(logits, labels)
            if not torch.isfinite(loss):
                raise RuntimeError("Loss non finie.")
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            running_loss += loss.item()
            if step % 100 == 0 or step == len(train_loader):
                print(f"Epoch {epoch}/{EPOCHS} | {step}/{len(train_loader)} | Loss {running_loss / step:.4f}", flush=True)

        scores = evaluate(model, val_loader, device)
        history.append({
            "epoch": epoch, "train_loss": running_loss / len(train_loader),
            "validation": scores
        })
        print(f"Epoch {epoch} | Macro-F1 val : {scores['macro_f1']:.4f} | Accuracy val : {scores['accuracy']:.4f}", flush=True)
        # Le test ne sert jamais à choisir une époque.
        if scores["macro_f1"] > best_f1:
            best_f1 = scores["macro_f1"]
            best_epoch = epoch
            model.save_pretrained(output)
            tokenizer.save_pretrained(output)
            print("Meilleur checkpoint sauvegardé.", flush=True)

    fit_seconds = perf_counter() - start
    del optimizer, model
    torch.cuda.empty_cache()
    # Recharger le checkpoint choisi sur validation, puis évaluer le test.
    model = AutoModelForSequenceClassification.from_pretrained(output, local_files_only=True).to(device)
    tokenizer = AutoTokenizer.from_pretrained(output, local_files_only=True)
    reloaded = evaluate(model, val_loader, device)
    original = history[best_epoch - 1]["validation"]
    assert reloaded["confusion_matrix"] == original["confusion_matrix"]

    test_loader = make_loader(data[data["split"] == "test"], tokenizer)
    test_scores = evaluate(model, test_loader, device)
    report = {
        "go_reference": go_ref, "seed": SEED, "b1_sha256": digest,
        "labels": LABELS, "base_model": MODEL_ID,
        "configuration": {
            "epochs": EPOCHS, "batch_size": BATCH_SIZE,
            "max_length": MAX_LENGTH, "learning_rate": LEARNING_RATE,
            "class_weights": weights.cpu().tolist(), "precision": "float32",
            "gpu": torch.cuda.get_device_name(0)
        },
        "history": history, "selected_epoch": best_epoch,
        "fit_and_validation_seconds": fit_seconds,
        "validation": original, "test": test_scores,
        "artifact": output.relative_to(ROOT).as_posix(), "reload_test": "OK"
    }
    path = ROOT / "reports/customer_transformer.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Époque retenue :", best_epoch, flush=True)
    print("Macro-F1 test :", test_scores["macro_f1"], flush=True)
    print("Accuracy test :", test_scores["accuracy"], flush=True)
    print("Rapport :", path, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--go-ref", required=True)
    args = parser.parse_args()
    train(args.go_ref)
