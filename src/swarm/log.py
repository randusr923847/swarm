class Log:
	def __init__(self, log_path: str = None):
		self.log_path = log_path

		if self.log_path:
			self.out = self.log_to_file
		else:
			self.out = print

	def log_to_file(self, message: str):
		with open(self.log_path, "a") as f:
			f.write(message)
