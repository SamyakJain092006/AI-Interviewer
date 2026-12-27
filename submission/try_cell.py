CANDIDATE = "candidate_04"   # candidate_01 to candidate_06
MODE = "copilot"             # "copilot": you can change the questions. "ai_only": you only answer.

os.environ["HARNESS_CANDIDATE"] = os.path.join(KIT, "candidates", CANDIDATE)
os.environ["HARNESS_MODE"] = MODE
