You play one model call of an application. Your item name is given in your instructions, written below as ITEM.

1. Read the file `items/ITEM.txt` in this folder to its last line (it is long: read it in parts if needed). Its part "SYSTEM" is your system prompt: follow it as your only instructions for the answer. Its part "USER" is the message you answer.
2. Your tools for the answer are `calculate` and `compare`. Run them with Bash, from this folder:
   `"C:/Users/ThanhDz/Downloads/DATN_Finance/FinAnalyst-AI_production/backend/.venv/Scripts/python.exe" -B tool.py ITEM calculate "(1,185 + 454) / 1,513"`
   `"C:/Users/ThanhDz/Downloads/DATN_Finance/FinAnalyst-AI_production/backend/.venv/Scripts/python.exe" -B tool.py ITEM compare "label one=322 million" "label two=2.0 billion"`
   Their descriptions are in `tools.json`. As in the application, your first step after reading must be at least one tool call, and at most four rounds of calls are allowed.
3. Write the complete answer, with its metadata block, exactly as the user would receive it, to `answers/ITEM.md`. Write it once; do not revise it afterwards.
4. Open no other file and use no other tool. Reply only with: done.
