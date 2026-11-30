# Prompt comparison: original vs. improved prompt (gpt-4o-mini, same input data)

| Product | Old: words | Old: paragraphs | Old: Markdown | New: words | New: paragraphs | New: Markdown |
|---|---|---|---|---|---|---|
| P001 Headphones | 295 | 11 | yes | 87 | 1 | no |
| P002 Smart Watch | 314 | 12 | yes | 75 | 1 | no |
| P003 Laptop Stand | 223 | 7 | yes | 69 | 1 | no |
| P101 Desk Lamp | 244 | 9 | yes | 82 | 1 | no |

Rule "60 to 90 words, one paragraph, plain text" -> met for 4 of 4 products.

## Invented details
- Old prompt: e.g. headphones "plush ear cushions and an adjustable headband" (not in the input).
- New prompt: no invented materials, sizes or extra features found. Every feature mentioned is in the input.

## What is still not perfect (limitation)
- Unverifiable marketing claims remain: "unparalleled sound quality", "designed for the modern audiophile",
  "energy-efficient" (desk lamp - only "LED" was given, the model inferred it).
- Slightly wrong meaning: "Enjoy the tranquility of your surroundings thanks to the noise-canceling feature"
  (noise cancelling blocks the surroundings out).
- The test product name "Valid Desk Lamp" is used literally in the text -> the model copies input names
  without judgement, so input data quality matters.
- Word count is only checked by us manually here; the code does not enforce the 60-90 words.

Files: `step3_results_*_original_prompt.json` (old) vs. `prompt_v2_results_*.json` (new),
run log: `prompt_v2_runs_output.txt`.
