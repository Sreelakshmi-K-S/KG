import json

from answer_generation.prompt_builder import PromptBuilder

with open("evidence_context.json", "r", encoding="utf-8") as file:
    context = json.load(file)

builder = PromptBuilder()
prompt = builder.build(context)

print("\nQUESTION:")
print(context.get("original_question"))

print("\nPROMPT LENGTH:")
print(len(prompt))

print("\nGENERATED PROMPT:")
print(prompt)

print("\n")