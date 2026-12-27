"""Dayo AI — native AI assistant for Dayo OS (Phase 17).

Privacy-first by design: local providers (Ollama, llama.cpp) are
the default; cloud providers stay disabled until the user enables
them and stores an API key in the credential store. Voice is
push-to-talk only, off by default. No data leaves the machine
unless the user explicitly sends a message to a cloud provider.
"""

__version__ = "1.0.0"
__all__ = ["engine", "providers", "credentials", "conversations",
           "models", "knowledge", "actions", "voice", "render",
           "config"]
