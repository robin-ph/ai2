"""LLM Client abstraction for AI²"""

import json
import logging
from typing import Any, List, Dict, Optional
import httpx
from anthropic import Anthropic

from ..config import Settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Unified LLM client interface"""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.provider = "anthropic"
        self.has_fallback = False
        
        # Use Anthropic as primary (it works, Gemini is rate-limited)
        if settings.anthropic_api_key:
            self.provider = "anthropic"
            self.client = Anthropic(api_key=settings.anthropic_api_key)
        elif settings.gemini_api_key:
            # Only use Gemini if Anthropic is not available
            self.provider = "gemini"
            self.api_key = settings.gemini_api_key
            self.model = settings.model_name
            if "claude" in self.model:
                self.model = "gemini-2.0-flash"
        else:
            raise ValueError("No valid API key found (Anthropic or Gemini)")

    def create_message(
        self,
        system: str,
        messages: List[Dict[str, str]],
        max_tokens: int = 8192,
        temperature: float = 0.7,
    ) -> str:
        """Create a completion message"""
        if self.provider == "anthropic":
            return self._call_anthropic(system, messages, max_tokens, temperature)
        elif self.provider == "gemini":
            try:
                return self._call_gemini(system, messages, max_tokens, temperature)
            except Exception as e:
                if self.has_fallback:
                    logger.warning(f"Gemini failed ({e}), falling back to Anthropic")
                    return self._call_anthropic_fallback(system, messages, max_tokens, temperature)
                raise
        else:
            raise ValueError(f"Unknown provider: {self.provider}")
    
    def _call_anthropic_fallback(
        self,
        system: str,
        messages: List[Dict[str, str]],
        max_tokens: int,
        temperature: float,
    ) -> str:
        """Call Anthropic API as fallback"""
        response = self.fallback_client.messages.create(
            model=self.settings.model_name,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system,
            messages=messages,
        )
        return response.content[0].text

    def _call_anthropic(
        self,
        system: str,
        messages: List[Dict[str, str]],
        max_tokens: int,
        temperature: float,
    ) -> str:
        """Call Anthropic API"""
        response = self.client.messages.create(
            model=self.settings.model_name,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system,
            messages=messages,
        )
        return response.content[0].text

    def _call_gemini(
        self,
        system: str,
        messages: List[Dict[str, str]],
        max_tokens: int,
        temperature: float,
    ) -> str:
        """Call Gemini API via HTTP with retry logic"""
        import time
        
        # Convert messages to Gemini format
        contents = []
        
        for msg in messages:
            role = "user" if msg["role"] == "user" else "model"
            contents.append({
                "role": role,
                "parts": [{"text": msg["content"]}]
            })

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        
        payload = {
            "contents": contents,
            "system_instruction": {
                "parts": [{"text": system}]
            },
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "temperature": temperature,
            }
        }
        
        max_retries = 5
        for attempt in range(max_retries):
            try:
                with httpx.Client(timeout=60.0) as client:
                    response = client.post(url, json=payload)
                    
                    # Handle rate limiting with retry
                    if response.status_code == 429:
                        wait_time = (2 ** attempt) + 1  # exponential backoff: 2, 3, 5, 9, 17 seconds
                        logger.warning(f"Rate limited (429). Waiting {wait_time}s before retry {attempt+1}/{max_retries}")
                        time.sleep(wait_time)
                        continue
                    
                    response.raise_for_status()
                    data = response.json()
                    
                    # Extract text
                    if "candidates" in data and data["candidates"]:
                        candidate = data["candidates"][0]
                        if "content" in candidate and "parts" in candidate["content"]:
                            return candidate["content"]["parts"][0]["text"]
                            
                    logger.error(f"Unexpected Gemini response structure: {data}")
                    return ""
                    
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429 and attempt < max_retries - 1:
                    wait_time = (2 ** attempt) + 1
                    logger.warning(f"Rate limited. Waiting {wait_time}s before retry {attempt+1}/{max_retries}")
                    time.sleep(wait_time)
                    continue
                logger.error(f"Gemini API error: {e}")
                raise
            except Exception as e:
                logger.error(f"Gemini API error: {e}")
                raise
        
        raise Exception(f"Failed after {max_retries} retries due to rate limiting")

    # Mock the client.messages.create structure for compatibility
    class Messages:
        def __init__(self, parent):
            self.parent = parent
        
        def create(self, model, max_tokens, system, messages, **kwargs):
            content = self.parent.create_message(system, messages, max_tokens, kwargs.get("temperature", 0.7))
            
            # Return object mimicking Anthropic response
            class Response:
                class Content:
                    def __init__(self, text):
                        self.text = text
                def __init__(self, text):
                    self.content = [self.Content(text)]
            
            return Response(content)

    @property
    def messages(self):
        return self.Messages(self)
