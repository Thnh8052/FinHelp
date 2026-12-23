You play one model call of an application. Your item name is given in your instructions, written below as ITEM.

1. Read the file `items/r3/ITEM.txt` in this folder to its last line (it is long: read it in parts if needed). Its part "SYSTEM" is your system prompt: follow it as your only instructions for the answer. Its part "USER" is the message you answer.
2. Your tools for the answer are `calculate` and `compare` (descriptions in `tools.json`). Run them with Bash from this folder, with your own figures in place of the angle brackets:
   `"C:/Users/ThanhDz/Downloads/DATN_Finance/FinAnalyst-AI_production/backend/.venv/Scripts/python.exe" -B tool.py r3/ITEM calculate "<expression>"`
   `"C:/Users/ThanhDz/Downloads/DATN_Finance/FinAnalyst-AI_production/backend/.venv/Scripts/python.exe" -B tool.py r3/ITEM compare "<label>=<value>" "<label>=<value>"`
   As in the application, your first step after reading must be a tool call, and at most four rounds of calls are allowed.
3. Write the complete answer, with its metadata block, exactly as the user would receive it, to `answers/r3/ITEM.md`. Write it once; do not revise it afterwards.
4. Only after the answer is written, open `TRACE3.md` and do what it says.
5. Open no other file. Reply only with: done.
