"""Local HF causal LM via PyTorch. Owner: Dev B."""
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from app.llm.base import LLM


class HFLocalLLM(LLM):
    def __init__(self, model_name: str, load_4bit: bool = False):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if self.device == "cuda" else torch.float32
        self.tok = AutoTokenizer.from_pretrained(model_name)
        if load_4bit and self.device == "cuda":  # optional: needs bitsandbytes
            from transformers import BitsAndBytesConfig
            self.model = AutoModelForCausalLM.from_pretrained(
                model_name, device_map="auto",
                quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=dtype))
        else:
            self.model = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype=dtype).to(self.device)

    def generate(self, messages, max_new_tokens=512, temperature=0.1) -> str:
        prompt = self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.tok(prompt, return_tensors="pt").to(self.device)
        with torch.no_grad():
            out = self.model.generate(
                **inputs, max_new_tokens=max_new_tokens,
                do_sample=temperature > 0, temperature=max(temperature, 1e-3),
            )
        return self.tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
