from api_wrapper import OpenAIWrapper

ai = OpenAIWrapper()

answer = ai.send_prompt("Explain Python in one sentence.")

print(answer)