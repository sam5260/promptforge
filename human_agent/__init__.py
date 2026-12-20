"""PromptForge human-simulation lab.

An offline synthetic-user harness for the next-message engine. A simulated
human (hidden goal, standing constraints, persona voice) holds a conversation
with a simulated assistant (fault-injecting arcs), then the promptforge engine
predicts the human's next message from the transcript cut at each assistant
turn. The oracle compares the prediction to what the simulated human actually
intended to send next.

Stdlib only. Deterministic per seed. See RESEARCH.md for the behaviour model
and runner.py for the batch / overnight driver.
"""

__all__ = ["__version__"]
__version__ = "1.0.0"
