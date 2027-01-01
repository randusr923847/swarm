from mlx_lm import stream_generate, load
from mlx_lm.sample_utils import make_sampler
from mlx_lm.models.cache import make_prompt_cache

from tools import Tools
from log import Log

class Agent:
	def __init__(
		self, 
		model_path: str,
		system_prompt: str,
		tools: Tools,
		logger: Log,
    max_steps: int = 20,
		max_tokens_per_step: int = 8192,
		reasoning_effort: str = "high",
		debug_print: bool = False,
	):
		self.model_path = model_path
		self.max_steps = max_steps
		self.max_tokens = max_tokens_per_step
		self.reasoning_effort = reasoning_effort

		self.model, self.tokenizer = load(self.model_path)

		self.system_prompt = system_prompt
		self.messages = [{"role": "system", "content": self.system_prompt}]

		self.prompt_cache = make_prompt_cache(self.model)
		self.tools = tools.as_dict()

		self.logger = logger
		self.debug_print = debug_print
		self.dprint(f"{model_path} agent initialized")

	def dprint(self, text: str):
		if self.debug_print:
			print(text)

	def generate_text(
		self,
		prompt: str,
		sampler = None
	) -> tuple[str, str | None]:
		parts, finish_reason = [], None

		for resp in stream_generate(
									model=self.model, 
									tokenizer=self.tokenizer, 
									prompt=prompt, 
									max_tokens=self.max_tokens,
									prompt_cache=self.prompt_cache,
									sampler=sampler
								):
			parts.append(resp.text)
			finish = getattr(resp, "finish_reason", finish_reason)

		return "".join(parts), finish_reason

	def run_task(
		self,
		task: str
	) -> str:
		messages = [
			{"role": "system", "content": self.system_prompt},
			{"role": "user", "content": task},
		]

		for step in range(self.max_steps):
			prompt = self.tokenizer.apply_chat_template(
				messages,
				add_generation_prompt=True,
				tools=list(self.tools.values()),
				reasoning_effort=self.reasoning_effort
			)

			text, finish_reason = self.generate_text(prompt)

			self.dprint(f"\n{text}\n")
			self.logger.out(f"\n{"="*10}\n{text}\n{"="*10}\n")

			if finish_reason == "length":
				raise RuntimeError("generation hit token cap!")

			tool_called = False
			pos = 0

			while (start_tool := text.find(self.tokenizer.tool_call_start, pos)) >= 0:
				tool_called = True
				start_tool += len(self.tokenizer.tool_call_start)
				end_tool = text.find(self.tokenizer.tool_call_end, start_tool)
				tool_call = self.tokenizer.tool_parser(text[start_tool:end_tool].strip())
				pos = end_tool + len(self.tokenizer.tool_call_end)

				try:
					self.dprint(f"tool call: {tool_call["name"]}")
					self.logger.out(f"\n{"-"*10}\ntool call:\n{tool_call["name"]}\n{tool_call["arguments"]}\n{"-"*10}\n")
					tool_result = self.tools[tool_call["name"]](**tool_call["arguments"])
				except Exception as e:
					failure_message = f"tool call failed: {type(e).__name__}: {str(e)}"

					messages.append(
						{"role": "tool", "name": tool_call["name"], "content": failure_message}
					)

					self.dprint(failure_message)
					self.logger.out(failure_message)
					continue

				messages.append(
					{"role": "tool", "name": tool_call["name"], "content": tool_result}
				)

			if not tool_called:
				return text

		return "[stopped after max steps reached]"


if __name__ == "__main__":
	import sys
	tools = Tools(inspection_path=sys.argv[1])
	logger = Log("test.log")
	agent = Agent(
						"models/Qwen3.8-27B-4bit", 
						"You are an agent, accomplish the given task with minimal steps, use a single tool call per step, and end with a final minimal text answer without any tool calls.", 
						tools,
						logger,
						reasoning_effort="medium"
					)

	agent.run_task("List the items in base directory.")
