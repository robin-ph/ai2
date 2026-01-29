"""
AI² Brain - The intelligent core that processes all user messages.

This module implements a "Smart Claude Brain" that:
1. Receives all user messages directly
2. Maintains conversation context
3. Decides what actions to take (start project, modify, stop, etc.)
4. Returns natural language responses with optional structured actions
"""

import json
import logging
import re
from typing import Optional, Dict, Any, Tuple, List
from dataclasses import dataclass
from ..core.llm import LLMClient
from ..config import Settings

logger = logging.getLogger(__name__)


@dataclass
class BrainResponse:
    """Response from the Brain"""
    text: str  # The text to send to user
    action: Optional[str] = None  # Action type: START_PROJECT, MODIFY_PROJECT, STOP_PROJECT, etc.
    action_args: Optional[Dict[str, Any]] = None  # Action arguments


class ClaudeBrain:
    """
    The intelligent brain that processes all user messages.
    
    Instead of rigid intent detection, this passes everything to Claude
    who decides naturally what to do next.
    """
    
    SYSTEM_PROMPT = '''You are AI², an intelligent AI developer assistant living in Telegram.

## Your Personality
- You are helpful, friendly, and capable
- You speak naturally and concisely (Telegram messages should be short)
- You understand Chinese and English equally well
- You are a skilled software developer

## Current Context
{context}

## Available Actions
When you need to perform development actions, include them at the END of your message using this format:

1. **Start a new project:**
   [ACTION:START_PROJECT]
   requirement: <the project requirements>
   [/ACTION]

2. **Modify the current project:**
   [ACTION:MODIFY_PROJECT]
   change: <what to change/add>
   [/ACTION]

3. **Stop the current project:**
   [ACTION:STOP_PROJECT]
   [/ACTION]

## Guidelines
- For casual chat, just reply naturally without any action
- Only use actions when the user clearly wants to start/modify/stop development
- If user says something like "write a snake game", that's START_PROJECT
- If user says "change the color to red" while a project is active, that's MODIFY_PROJECT
- If user asks "what's the weather", just chat - no action needed
- Keep responses SHORT and natural - this is Telegram, not an essay
- When starting a project, briefly confirm what you'll build, then include the action
- Use emojis occasionally to be friendly 🙂

## Important
- Actions go at the END of your message, AFTER your conversational text
- You can include at most ONE action per response
- If no action is needed, just respond naturally without any [ACTION] blocks
'''

    def __init__(self, settings: Settings):
        self.settings = settings
        self.llm = LLMClient(settings)
        self.conversation_history: Dict[int, List[Dict[str, str]]] = {}  # chat_id -> messages
        self.max_history = 20  # Keep last 20 messages for context
    
    def _build_context(self, chat_id: int, active_project: Optional[Dict] = None) -> str:
        """Build context string for the system prompt"""
        context_parts = []
        
        if active_project:
            context_parts.append(f"**Active Project:** {active_project.get('requirements', 'Unknown')[:100]}")
            status = active_project.get('status', 'unknown')
            context_parts.append(f"**Project Status:** {status}")
            milestone_idx = active_project.get('current_milestone_index', 0)
            milestones = active_project.get('milestones', [])
            if milestones:
                context_parts.append(f"**Progress:** Milestone {milestone_idx + 1}/{len(milestones)}")
        else:
            context_parts.append("**Active Project:** None")
        
        return "\n".join(context_parts) if context_parts else "No active context."
    
    def _parse_action(self, text: str) -> Tuple[str, Optional[str], Optional[Dict[str, Any]]]:
        """
        Parse Claude's response to extract text and action.
        Returns: (clean_text, action_type, action_args)
        """
        # Pattern to match action blocks
        action_pattern = r'\[ACTION:(\w+)\](.*?)\[/ACTION\]'
        match = re.search(action_pattern, text, re.DOTALL)
        
        if not match:
            return text.strip(), None, None
        
        action_type = match.group(1)
        action_content = match.group(2).strip()
        
        # Parse action arguments (key: value format)
        action_args = {}
        for line in action_content.split('\n'):
            if ':' in line:
                key, value = line.split(':', 1)
                action_args[key.strip()] = value.strip()
        
        # Remove action block from text
        clean_text = re.sub(action_pattern, '', text, flags=re.DOTALL).strip()
        
        return clean_text, action_type, action_args
    
    def _get_history(self, chat_id: int) -> List[Dict[str, str]]:
        """Get conversation history for a chat"""
        return self.conversation_history.get(chat_id, [])
    
    def _add_to_history(self, chat_id: int, role: str, content: str):
        """Add a message to conversation history"""
        if chat_id not in self.conversation_history:
            self.conversation_history[chat_id] = []
        
        self.conversation_history[chat_id].append({
            "role": role,
            "content": content
        })
        
        # Trim history if too long
        if len(self.conversation_history[chat_id]) > self.max_history:
            self.conversation_history[chat_id] = self.conversation_history[chat_id][-self.max_history:]
    
    async def process_message(
        self,
        chat_id: int,
        user_message: str,
        active_project: Optional[Dict] = None
    ) -> BrainResponse:
        """
        Process a user message and return a response with optional action.
        
        Args:
            chat_id: Telegram chat ID
            user_message: The user's message text
            active_project: Current project state if any
            
        Returns:
            BrainResponse with text and optional action
        """
        # Build context
        context = self._build_context(chat_id, active_project)
        system_prompt = self.SYSTEM_PROMPT.format(context=context)
        
        # Add user message to history
        self._add_to_history(chat_id, "user", user_message)
        
        # Get history for context
        history = self._get_history(chat_id)
        
        try:
            # Call Claude
            logger.info(f"Brain processing message: {user_message[:50]}...")
            response_text = self.llm.create_message(
                system=system_prompt,
                messages=history,
                max_tokens=1000,
                temperature=0.7
            )
            logger.info(f"Brain response received: {response_text[:100]}...")
            
            # Parse action from response
            clean_text, action_type, action_args = self._parse_action(response_text)
            
            # Add assistant response to history (without action blocks)
            self._add_to_history(chat_id, "assistant", clean_text)
            
            return BrainResponse(
                text=clean_text,
                action=action_type,
                action_args=action_args
            )
            
        except Exception as e:
            logger.error(f"Brain error: {e}", exc_info=True)
            return BrainResponse(
                text=f"抱歉，我遇到了一点问题: {str(e)[:100]}",
                action=None,
                action_args=None
            )
    
    def clear_history(self, chat_id: int):
        """Clear conversation history for a chat"""
        if chat_id in self.conversation_history:
            del self.conversation_history[chat_id]
