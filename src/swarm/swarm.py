from tools import Tools
from agent import Agent

def run(
	model
	planner_prompt, 
	worker_prompt
	inspection_path,
	output_path
):
	tools = Tools(inspection_path=inspection_path, output_path=output_path)

	# planner
	planner = Agent(model, planner_prompt, tools, max_steps=5000)
	planner.run_task("begin planning")

	potential_vulns = []

	# workers
	for potential_vuln in potential_vulns:
			worker = Agent(model, worker_prompt, tools, max_steps=2000)
			worker.run_task(potential_vuln)

	# summarize
	# tbd

if __name__ == "__main__":
	run()	
