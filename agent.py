"""
Cursor Agent CLI wrapper
"""

import asyncio
import json
import logging
from typing import Dict, Any, Optional

from config import CURSOR_CLI, TIMEOUT

logger = logging.getLogger(__name__)


async def call_cursor_agent(
    model: str,
    prompt: str,
    timeout: int = TIMEOUT
) -> Dict[str, Any]:
    """
    Call cursor agent CLI and return the result.
    
    Args:
        model: Model name (e.g., "sonnet-4.5")
        prompt: The prompt to send
        timeout: Timeout in seconds
    
    Returns:
        Parsed JSON response from cursor agent
    """
    cmd = [
        CURSOR_CLI, "agent",
        "--print",
        "--output-format", "json",
        "--model", model,
        prompt
    ]
    
    logger.info(f"Calling cursor agent with model={model}, prompt_length={len(prompt)}")
    
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(),
            timeout=timeout
        )
        
        stdout_text = stdout.decode("utf-8").strip()
        stderr_text = stderr.decode("utf-8").strip()
        
        if stderr_text:
            logger.warning(f"Cursor agent stderr: {stderr_text}")
        
        if proc.returncode != 0:
            logger.error(f"Cursor agent failed with code {proc.returncode}")
            return {
                "type": "result",
                "subtype": "error",
                "is_error": True,
                "result": stderr_text or f"Process exited with code {proc.returncode}",
                "request_id": "error"
            }
        
        if not stdout_text:
            return {
                "type": "result",
                "subtype": "error",
                "is_error": True,
                "result": "Empty response from cursor agent",
                "request_id": "error"
            }
        
        result = json.loads(stdout_text)
        logger.info(f"Cursor agent response: type={result.get('type')}, success={not result.get('is_error')}")
        return result
        
    except asyncio.TimeoutError:
        logger.error(f"Cursor agent timed out after {timeout}s")
        return {
            "type": "result",
            "subtype": "error",
            "is_error": True,
            "result": f"Request timed out after {timeout} seconds",
            "request_id": "timeout"
        }
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse cursor agent response: {e}")
        return {
            "type": "result",
            "subtype": "error",
            "is_error": True,
            "result": f"Invalid JSON response: {stdout_text[:200]}",
            "request_id": "parse_error"
        }
    except Exception as e:
        logger.error(f"Cursor agent error: {e}")
        return {
            "type": "result",
            "subtype": "error",
            "is_error": True,
            "result": str(e),
            "request_id": "exception"
        }


async def check_cursor_agent_available() -> bool:
    """Check if cursor agent CLI is available and authenticated."""
    try:
        proc = await asyncio.create_subprocess_exec(
            CURSOR_CLI, "agent", "status",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
        output = stdout.decode("utf-8")
        return "Login successful" in output or "Logged in" in output
    except Exception as e:
        logger.error(f"Failed to check cursor agent status: {e}")
        return False
