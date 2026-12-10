# Week 2, Day 2 · Etsy listing generator

Alexandra Dragon · Ironhack AI Consulting · Path 1

## Goal and code

Refactor the Day 4 Etsy generator so a saved draft can be checked again without downloading the photo or paying for another generation. The [executed notebook](Wk2_Day2_Etsy_Refactor_Final.ipynb) includes the checklist, helper functions, tests, and an optional one-product generation workflow. The [Day 4 batch](batch_results.json) contains the original prompts and generated listings used in the replay.

## Input, run, and final output

Open the notebook with Python 3 and Pydantic 2. Keep the two linked files together and run the code cells in order. The default run is offline.

The local chestnut draft begins “Discover the natural charm of these wild foraged horse chestnuts.” Its full text is in the notebook. Counting whitespace-separated words and comparing with the inclusive 150–200 range produced:

```text
REVIEW: Description is 127 words. Expected 150–200.
```

The independent replay also checked every full listing against the stored Day 4 result before reviewing its word count.

| Saved Day 4 draft | Words | Final decision |
| --- | ---: | --- |
| Horse chestnuts | 83 | REVIEW |
| Art Nouveau pouch | 94 | REVIEW |
| Raven pillow cover | 102 | REVIEW |

The 83-word chestnut text starts “Add a touch of natural beauty.” It is a different draft from the 127-word local example. All three archived listings matched their original saved fields.

## Changes and test evidence

- Extracted JSON loading, saved-listing selection, response parsing, API calls, and description review into separate functions.
- Confirmed that 149 and 201 words trigger review and that 150 and 200 pass.
- Exercised a missing file, malformed JSON, and a damaged cached entry. The malformed input reported line 1, column 14. The missing description identified the specific batch entry and field.
- Replayed a saved response wrapped in Markdown code fences through the generation function. The result matched the original listing with no API client.
- Loaded the three products from the course sample and confirmed that Pydantic rejects a negative price.

## Failure and limitation

The local draft was 23 words short. The Day 4 validator accepted it because it only checked that the description was text. The new review step flags it and preserves the draft for editing. This run exercised stored responses. Live OpenAI requests and the SDK-specific network and API error handlers were not exercised.

## Reusable rule

Save the raw response first. Check formatting and business requirements locally before deciding whether a new model call is worth making.
