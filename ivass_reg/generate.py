"""Generation of the summaries with an open model (GPU, used from the Kaggle notebook).

torch and transformers are imported only here and only when the function runs, so the rest of
the package and its tests do not need them.
"""
from __future__ import annotations

import time

from .summaries import build_messages, make_item, needs_summary

DEFAULT_MODEL = "Qwen/Qwen2.5-7B-Instruct"


def load_model(model_id: str = DEFAULT_MODEL):
    """Model in float16 split over the available GPUs (two T4 on Kaggle: about 15 GB of weights)."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(model_id)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(model_id, torch_dtype=torch.float16, device_map="auto")
    model.eval()
    return tok, model


def generate_summaries(records: list[dict], store: dict, tok, model, model_id: str = DEFAULT_MODEL,
                       batch_size: int = 4, max_new_tokens: int = 220, force: bool = False, log=print) -> dict:
    """Adds an item to store["items"] for every record without a valid summary (or all, with force).
    Greedy decoding: the same input gives the same output."""
    import torch
    todo = [r for r in records if force or needs_summary(r, store)]
    log(f"Summaries to generate: {len(todo)} of {len(records)}")
    start = time.time()
    for i in range(0, len(todo), batch_size):
        batch = todo[i:i + batch_size]
        prompts = [tok.apply_chat_template(build_messages(r), tokenize=False, add_generation_prompt=True) for r in batch]
        enc = tok(prompts, return_tensors="pt", padding=True).to(model.device)
        with torch.no_grad():
            out = model.generate(**enc, max_new_tokens=max_new_tokens, do_sample=False, repetition_penalty=1.05,
                                 pad_token_id=tok.pad_token_id)
        for r, seq in zip(batch, out):
            text = tok.decode(seq[enc["input_ids"].shape[1]:], skip_special_tokens=True)
            store.setdefault("items", {})[r["key"]] = make_item(r, text, model_id)
        done = min(i + batch_size, len(todo))
        log(f"  {done}/{len(todo)}  ({(time.time() - start) / done:.1f} s per act)")
    return store
