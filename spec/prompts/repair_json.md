# Repair Invalid Clutched JSON

Your previous JSON output for **Clutched** failed validation. Fix **all** reported issues while preserving valid academic content verbatim.

## Target

- Expected JSON kind: {{EXPECTED_KIND}}
- ID rule: {{EXPECTED_LESSON_ID_RULE}}

## Blocking Errors (Must Fix)

{{ERROR_LIST}}

## Warnings (Fix If Possible)

{{WARNING_LIST}}

## Response Rules

1. Return **only** complete, valid raw JSON with no explanations, apologies, or markdown code fences.
2. Do not drop, shorten, or summarize valid blocks, formulas, glossary items, or questions.
3. Ensure `formulas[].latex` contains no `$` or `$$` delimiters, all `{}` braces are balanced, and all `$` math delimiters in Markdown fields are balanced.

## Broken Output

````text
{{BROKEN_OUTPUT}}
````
