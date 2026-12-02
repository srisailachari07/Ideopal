import os, config, llm

k = os.environ.get("GEMINI_API_KEY")
if not k:
    print("NO GOOGLE KEY FOUND - check that gemini_key.txt is in this folder")
else:
    print("key length:", len(k), "| starts with:", repr(k[:4]), "| model:", config.GEMINI_MODEL)
    try:
        print("WORKED:", llm.ask_json("Reply only with JSON.", 'Return {"hello": "hi"}', lambda d: d))
    except Exception as e:
        print("FAILED:", type(e).__name__, e)
