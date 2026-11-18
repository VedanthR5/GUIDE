"""Exercise the installed PyTorch generation loop without downloading weights."""

import pytest

from guide.answers import STOP_STRINGS
from guide.draft import PROMPT, draft_and_features, kept_generation


def test_multitoken_followup_stops_generation_before_eos(monkeypatch):
    torch = pytest.importorskip("torch")
    pytest.importorskip("transformers")
    from tokenizers import Tokenizer, decoders, models
    from transformers import PhiConfig, PhiForCausalLM, PreTrainedTokenizerFast

    # A character tokenizer with one merge. Its 'ns' token completes the
    # singular stop string and includes the 's' of the plural heading.
    pieces = ["<end>", "<unk>", "\n", *(chr(i) for i in range(32, 127)), "ns"]
    vocab = {piece: index for index, piece in enumerate(pieces)}
    backend = Tokenizer(models.BPE(vocab, [("n", "s")], unk_token="<unk>"))
    backend.decoder = decoders.Fuse()
    tokenizer = PreTrainedTokenizerFast(tokenizer_object=backend, eos_token="<end>", pad_token="<end>")
    model = PhiForCausalLM(
        PhiConfig(
            vocab_size=len(vocab),
            hidden_size=16,
            intermediate_size=32,
            num_hidden_layers=1,
            num_attention_heads=2,
            num_key_value_heads=2,
            eos_token_id=tokenizer.eos_token_id,
            pad_token_id=tokenizer.pad_token_id,
        )
    ).eval()

    prompt = tokenizer("Q", return_tensors="pt", return_token_type_ids=False)
    completion = "3\nFollow-up Questions: 9"
    planned = tokenizer.encode(completion) + [tokenizer.eos_token_id]
    prompt_len = prompt.input_ids.shape[-1]

    def allowed_next_token(batch_index, ids):
        return [planned[len(ids) - prompt_len]]

    def generate(**kwargs):
        output = model.generate(
            **prompt,
            prefix_allowed_tokens_fn=allowed_next_token,
            do_sample=False,
            max_new_tokens=len(planned),
            **kwargs,
        )
        return output[0, prompt_len:].tolist()

    assert generate() == planned
    stopped = generate(stop_strings=list(STOP_STRINGS), tokenizer=tokenizer)
    assert tokenizer.decode(stopped) == "3\nFollow-up Questions"
    assert tokenizer.eos_token_id not in stopped and len(stopped) < len(planned)
    assert kept_generation(tokenizer, stopped, len(planned)) == ([vocab["3"]], "3", [(0, 1)], "stop_string")

    # Exercise the production generation + feature entry point. Compare its
    # retained token against an independent forward pass over prompt + "3".
    original_generate = model.generate

    def forced_generate(input_ids, **kwargs):
        size = input_ids.shape[1]
        return original_generate(input_ids, prefix_allowed_tokens_fn=lambda _, ids: [planned[len(ids) - size]], **kwargs)

    monkeypatch.setattr(model, "generate", forced_generate)
    row = draft_and_features(model, tokenizer, "Q", max_new_tokens=len(planned))
    assert (row["draft"], row["token_ids"], row["stop_reason"]) == ("3", [vocab["3"]], "stop_string")
    assert row["line_spans"] == row["token_spans"] == [(0, 1)]
    ids = tokenizer.encode(PROMPT.format(question="Q")) + [vocab["3"]]
    with torch.no_grad():
        reference = model(torch.tensor([ids]), output_hidden_states=True)
    log_probs = reference.logits[0, -2].log_softmax(-1)
    assert row["logprob"] == pytest.approx([log_probs[vocab["3"]].item()])
    hidden = reference.hidden_states[len(reference.hidden_states) // 2][0, -1]
    assert torch.equal(torch.from_numpy(row["_line_hidden"][0]), hidden.half())
