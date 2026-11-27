from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig


MODEL_ID = "Qwen/Qwen3-8B"
CACHE_DIR = Path(__file__).resolve().parent / "models"


def load_llm():
    """모델 파일을 내려받아 4비트로 GPU에 불러옵니다."""
    if not torch.cuda.is_available():
        raise RuntimeError("GPU를 사용할 수 없습니다. CUDA 지원 PyTorch 설치를 확인하세요.")

    print("사용 GPU:", torch.cuda.get_device_name(0))
    print("저장된 모델을 GPU에 불러오는 중입니다.")
    quantization = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.float16,
    )
    tokenizer = AutoTokenizer.from_pretrained(
        MODEL_ID, cache_dir=str(CACHE_DIR), local_files_only=True
    )
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_ID,
        cache_dir=str(CACHE_DIR),
        local_files_only=True,
        quantization_config=quantization,
        device_map={"": 0},
        dtype=torch.float16,
    )
    model.eval()
    return tokenizer, model


def generate_answer(question, tokenizer, model):
    """질문을 채팅 형식으로 변환하고 답변 텍스트만 반환합니다."""
    messages = [
        {"role": "system", "content": "한국어로 간결하게 답하는 도우미입니다."},
        {"role": "user", "content": question},
    ]
    return generate_messages(messages, tokenizer, model)


def generate_messages(messages, tokenizer, model, max_new_tokens=256):
    """시스템 지시, 대화, 검색 자료를 포함한 메시지에서 답변을 생성합니다."""
    prompt = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False).to(model.device)
    if inputs["input_ids"].shape[1] > 3500:
        raise ValueError("이번 테스트에서는 질문을 더 짧게 입력해 주세요.")
    with torch.inference_mode():
        output = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            pad_token_id=tokenizer.eos_token_id,
        )
    answer_tokens = output[0, inputs["input_ids"].shape[1]:]
    return tokenizer.decode(answer_tokens, skip_special_tokens=True).strip()


if __name__ == "__main__":
    tokenizer, model = load_llm()
    question = input("질문: ").strip()
    if question:
        print("답변:", generate_answer(question, tokenizer, model))
    else:
        print("질문을 입력하지 않아 종료합니다.")
