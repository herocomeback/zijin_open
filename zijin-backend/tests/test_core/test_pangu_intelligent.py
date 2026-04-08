import pytest
import json
from unittest.mock import MagicMock, AsyncMock
from app.core.pangu import PanguPlanner
from app.db import models
from app.services.llm_client import ChatResponse

@pytest.mark.asyncio
async def test_generate_plan_intelligent():
    # Mock DB
    mock_db = MagicMock()
    
    # Mock Agents
    # Agent 1: Writer (Produces 'content')
    agent1 = models.Agent(
        module="scribe", agent_id="writer", version="1.0.0", status="active",
        name="Scribe Writer",
        capabilities=["write"],
        input_schema={"properties": {"topic": {"type": "string"}}},
        output_schema={"properties": {"content": {"type": "string"}}}
    )
    # Agent 2: Validator (Consumes 'content')
    agent2 = models.Agent(
        module="oracle", agent_id="validator", version="1.0.0", status="active",
        name="Oracle Validator",
        capabilities=["validate"],
        input_schema={"properties": {"content": {"type": "string"}}},
        output_schema={"properties": {"is_valid": {"type": "boolean"}}}
    )
    
    # Mock DB Query for CapabilityIndex
    mock_query = MagicMock()
    mock_db.query.return_value = mock_query
    # Chain filter calls
    mock_query.filter.return_value = mock_query
    mock_query.all.return_value = [agent1, agent2]

    # Mock LLM Client
    mock_llm = MagicMock()
    # LLM Analysis Result: need 'write' and 'validate'
    mock_llm.chat = AsyncMock(return_value=ChatResponse(
        content=json.dumps({
            "required_capabilities": ["write", "validate"],
            "languages": ["zh"],
            "content_type": "blog",
            "domain": "tech"
        }),
        role="assistant"
    ))

    planner = PanguPlanner(db=mock_db, llm_client=mock_llm)
    
    # Execute
    dsl = await planner.generate_plan_intelligent("Write a secure blog")
    
    print(f"Generated DSL:\n{dsl}")
    
    # Assertions
    # Check basic fields (JSON format)
    assert '"version": "1.0.0"' in dsl
    assert '"scribe_writer"' in dsl
    assert '"oracle_validator"' in dsl
    
    # Check for IO mappings
    # Writer should take input from global input
    assert '"topic": "$.input.topic"' in dsl
    
    # Validator should take input from Writer
    # unique_key is scribe_writer, mapped to step_id "writer"
    # inputs: { "content": "$.steps.writer.outputs.content" }
    assert '"content": "$.steps.writer.outputs.content"' in dsl
    
    # Also check execution order
    # Writer must appear before Validator
    writer_idx = dsl.find('"id": "writer"')
    validator_idx = dsl.find('"id": "validator"')
    assert writer_idx < validator_idx

