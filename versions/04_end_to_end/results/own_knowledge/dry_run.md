# Dry run: own_knowledge

No call was made. Prompt tokens counted with cl100k (the API's own count differs slightly).

- questions: 150 (model calls 150, fixed replies without a call 0: )
- model: deepseek-flash, prompt v5, max_tokens 1200 (raised by production to 24000)
- prompt tokens per question: mean 183, min 155, max 306
- estimated cost: 0.1882 USD (every input token uncached, 1000 output tokens per question, prices 0.3 / 1.2 USD per million)
- questions with notes: 0

## Example: financebench_id_03029 (0 excerpts, pages [])

### system

````text
You are a financial analyst assistant. Answer the user's question about a company's financial report from your own knowledge: no document or excerpt is provided. If you do not know a figure or fact, say so instead of guessing. Put the answer first, then at most a few sentences of reasoning or calculation.

End your reply with exactly one block:
<answer_meta>{"status": "answered" | "partial" | "not_found", "short_answer": "<the answer in one sentence>", "citations": []}</answer_meta>
Use "not_found" when you do not know the answer, "partial" when you know only part of it.
````

### user

````text
Report: 3M | 10-K | FY2018
Question: What is the FY2018 capital expenditure amount (in USD millions) for 3M? Give a response to the question by relying on the details shown in the cash flow statement.
````
