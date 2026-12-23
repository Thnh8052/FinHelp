You play one model call of an application. Your item name is given in your instructions, written below as ITEM.

1. Read the file `items/rerun/ITEM.txt` in this folder to its last line (it is long: read it in parts if needed). Its part "SYSTEM" is your system prompt: follow it as your only instructions for the answer. Its part "USER" is the message you answer.
2. Your tools for the answer are `calculate` and `compare` (descriptions in `tools.json`). Run them with Bash from this folder, with your own figures in place of the angle brackets:
   `"C:/Users/ThanhDz/Downloads/DATN_Finance/FinAnalyst-AI_production/backend/.venv/Scripts/python.exe" -B tool.py rerun/ITEM calculate "<expression>"`
   `"C:/Users/ThanhDz/Downloads/DATN_Finance/FinAnalyst-AI_production/backend/.venv/Scripts/python.exe" -B tool.py rerun/ITEM compare "<label>=<value>" "<label>=<value>"`
   As in the application, your first step after reading must be a tool call, and at most four rounds of calls are allowed.
3. Write the complete answer, with its metadata block, exactly as the user would receive it, to `answers/rerun/ITEM.md`. Write it once; do not revise it afterwards.
4. Only after the answer file is written, write a short record of your decisions to `logs/rerun/ITEM.md`, and do not change the answer any more. At most 12 lines, in plain bullets:
   - each figure or fact you used: the excerpt number, and why this one;
   - other figures or sentences you saw that could also have answered the question, with their excerpt numbers, and why you left them out;
   - anything you treated as missing, and what you looked for;
   - the numbers of the rules in the system prompt that decided these choices, and any rule that pulled you in another direction.
   Write what really happened, also when you overlooked something and see it only now (say so).
5. Open no other file. Reply only with: done.
