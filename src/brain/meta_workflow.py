"""
Meta Workflow (Deep Thinking): 策略脑构建思维链 → 编排层执行 → 汇总报告。
基于 LangGraph 实现，支持本地 Ollama 模型。

三层架构：
1. planning_node (策略脑): 构建思维链 (CoT)
2. orchestration_node (编排层): 按思维链调用 skills
3. compilation_node (汇总): 整合结果
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage

logger = logging.getLogger(__name__)


@dataclass
class MetaState:
    """工作流状态"""
    user_input: str = ""
    session_id: str = ""
    user_id: str = ""
    plan: List[Dict[str, Any]] = field(default_factory=list)
    task_type: str = ""
    current_step: int = 0
    thinking_logs: List[Dict[str, str]] = field(default_factory=list)
    step_outputs: List[str] = field(default_factory=list)
    search_context: str = ""
    memory_context: str = ""
    analysis: str = ""
    content: str = ""
    evaluation: Dict[str, Any] = field(default_factory=dict)
    need_revision: bool = False
    stage_durations: Dict[str, float] = field(default_factory=dict)


def _append_thinking(state: MetaState, step_name: str, thought: str) -> List[Dict]:
    logs = list(state.thinking_logs or [])
    logs.append({
        "step": step_name,
        "thought": thought,
        "timestamp": datetime.now(timezone.utc).isoformat()
    })
    return logs


def _ensure_meta_state(state: dict) -> MetaState:
    """确保状态是 MetaState 类型"""
    if isinstance(state, MetaState):
        return state
    return MetaState(
        user_input=state.get("user_input", ""),
        session_id=state.get("session_id", ""),
        user_id=state.get("user_id", ""),
        plan=state.get("plan", []),
        task_type=state.get("task_type", ""),
        current_step=state.get("current_step", 0),
        thinking_logs=state.get("thinking_logs", []),
        step_outputs=state.get("step_outputs", []),
        search_context=state.get("search_context", ""),
        memory_context=state.get("memory_context", ""),
        analysis=state.get("analysis", ""),
        content=state.get("content", ""),
        evaluation=state.get("evaluation", {}),
        need_revision=state.get("need_revision", False),
        stage_durations=state.get("stage_durations", {}),
    )


def build_meta_workflow(
    skill_registry: Optional[Dict[str, Any]] = None,
    vault: Optional[Any] = None,
    ollama_url: str = "http://localhost:11434",
    ollama_model: str = "llama3",
    metrics: Optional[Dict] = None,
) -> Any:
    """
    构建元工作流
    
    Args:
        skill_registry: 技能注册表 {name: skill_instance}
        vault: 记忆服务
        ollama_url: Ollama 服务地址
        ollama_model: Ollama 模型名称
        metrics: 指标收集
    """
    from langgraph.graph import END, StateGraph
    
    try:
        from langchain_ollama import ChatOllama
        llm = ChatOllama(
            base_url=ollama_url,
            model=ollama_model,
            temperature=0.7,
        )
    except ImportError:
        logger.warning("langchain-ollama not installed, using dummy LLM")
        llm = None

    registry = skill_registry or {}
    use_metrics = metrics is not None

    def _plan_to_prompt(plan: List[Dict], available_skills: List[str]) -> str:
        skills_str = ", ".join(available_skills) or "无"
        plan_str = json.dumps(plan, ensure_ascii=False, indent=2)
        return f"""你是一个策略规划专家。根据用户意图规划执行步骤。

可用技能: {skills_str}

用户输入: {{user_input}}

请规划执行步骤，返回 JSON 格式:
{{
    "plan": [
        {{"step": "技能名", "params": {{"参数": "值"}}, "reason": "原因"}}
    ],
    "task_type": "任务类型",
    "reason": "规划理由"
}}

当前规划: {plan_str}"""

    async def planning_node(state: MetaState) -> dict:
        """
        策略脑：以专家原则根据用户意图构建思维链 (Chain of Thought)
        """
        t0 = time.perf_counter()
        state = _ensure_meta_state(state)
        user_input = state.user_input or ""
        
        available_skills = list(registry.keys())
        
        # 简单任务直接路由到技能
        for skill_name in available_skills:
            if skill_name.lower() in user_input.lower():
                plan = [{"step": skill_name, "params": {"message": user_input}, "reason": f"检测到关键词 {skill_name}"}]
                return {
                    "user_input": user_input,
                    "plan": plan,
                    "task_type": "skill_execution",
                    "current_step": 0,
                    "thinking_logs": _append_thinking(state, "策略脑", f"直接路由到技能 {skill_name}"),
                    "step_outputs": [],
                    "stage_durations": {"planning": time.perf_counter() - t0},
                }

        # 复杂任务用 LLM 规划
        if llm is None:
            # 无 LLM 时使用默认技能
            plan = [{"step": available_skills[0] if available_skills else "echo", "params": {"message": user_input}, "reason": "默认技能"}]
            return {
                "user_input": user_input,
                "plan": plan,
                "task_type": "default",
                "current_step": 0,
                "thinking_logs": _append_thinking(state, "策略脑", "无 LLM，使用默认技能"),
                "step_outputs": [],
                "stage_durations": {"planning": time.perf_counter() - t0},
            }

        try:
            prompt = _plan_to_prompt(state.plan or [], available_skills)
            messages = [
                SystemMessage(content="你是一个策略规划专家。返回 JSON 格式的规划结果。"),
                HumanMessage(content=prompt.replace("{user_input}", user_input))
            ]
            response = await llm.ainvoke(messages)
            content = response.content if hasattr(response, 'content') else str(response)
            
            # 解析 JSON
            try:
                result = json.loads(content)
                plan = result.get("plan", [])
                task_type = result.get("task_type", "unknown")
            except json.JSONDecodeError:
                # 尝试提取 JSON
                import re
                match = re.search(r'\{[\s\S]*\}', content)
                if match:
                    result = json.loads(match.group())
                    plan = result.get("plan", [])
                    task_type = result.get("task_type", "unknown")
                else:
                    plan = [{"step": available_skills[0] if available_skills else "echo", "params": {"message": user_input}, "reason": "解析失败，使用默认"}]
                    task_type = "fallback"

            duration = time.perf_counter() - t0
            logger.info(f"planning_node 完成, duration={duration:.2f}s, plan={plan}")
            
            return {
                "user_input": user_input,
                "plan": plan,
                "task_type": task_type,
                "current_step": 0,
                "thinking_logs": _append_thinking(state, "策略脑", f"规划完成: {task_type}"),
                "step_outputs": [],
                "stage_durations": {"planning": duration},
            }
        except Exception as e:
            logger.error(f"planning_node error: {e}")
            plan = [{"step": available_skills[0] if available_skills else "echo", "params": {"message": user_input}, "reason": "规划失败"}]
            return {
                "user_input": user_input,
                "plan": plan,
                "task_type": "error",
                "current_step": 0,
                "thinking_logs": _append_thinking(state, "策略脑", f"规划出错: {e}"),
                "step_outputs": [],
                "stage_durations": {"planning": time.perf_counter() - t0},
            }

    async def orchestration_node(state: MetaState) -> dict:
        """
        编排层：按思维链顺序执行各步骤
        """
        t0 = time.perf_counter()
        state = _ensure_meta_state(state)
        
        plan = state.plan or []
        current_step = state.current_step
        step_outputs = list(state.step_outputs or [])
        
        if current_step >= len(plan):
            return {
                "step_outputs": step_outputs,
                "stage_durations": {**state.stage_durations, "orchestration": time.perf_counter() - t0},
            }
        
        # 执行当前步骤
        step = plan[current_step]
        skill_name = step.get("step", "")
        params = step.get("params", {})
        
        # 添加 user_input 到 params
        if "message" not in params and "query" not in params:
            params["message"] = state.user_input
        
        output = ""
        if skill_name in registry:
            try:
                skill = registry[skill_name]
                result = skill.invoke(**params)
                output = str(result) if result else ""
                logger.info(f"orchestration_node 执行技能 {skill_name}: {output[:100]}")
            except Exception as e:
                output = f"Error: {e}"
                logger.error(f"orchestration_node skill error: {e}")
        else:
            output = f"Skill {skill_name} not found"
        
        step_outputs.append(output)
        
        return {
            "current_step": current_step + 1,
            "step_outputs": step_outputs,
            "stage_durations": {**state.stage_durations, "orchestration": time.perf_counter() - t0},
        }

    async def compilation_node(state: MetaState) -> dict:
        """
        汇总层：整合所有步骤输出为最终结果
        """
        t0 = time.perf_counter()
        state = _ensure_meta_state(state)
        
        step_outputs = state.step_outputs or []
        
        # 简单合并输出
        if not step_outputs:
            content = "无输出"
        elif len(step_outputs) == 1:
            content = step_outputs[0]
        else:
            content = "\n\n---\n\n".join(step_outputs)
        
        # 如果有 Vault，保存到记忆
        if vault is not None:
            try:
                vault.add_fact(f"用户输入: {state.user_input}", tag="conversation")
                vault.add_fact(f"系统输出: {content[:500]}", tag="conversation")
            except Exception as e:
                logger.warning(f"vault save error: {e}")
        
        duration = time.perf_counter() - t0
        logger.info(f"compilation_node 完成, duration={duration:.2f}s")
        
        return {
            "content": content,
            "thinking_logs": _append_thinking(state, "汇总", f"生成最终输出 ({len(content)} chars)"),
            "stage_durations": {**state.stage_durations, "compilation": duration},
        }

    def should_continue(state: MetaState) -> str:
        """判断是否继续执行"""
        state = _ensure_meta_state(state)
        if state.current_step >= len(state.plan or []):
            return "end"
        return "continue"

    # 构建 LangGraph
    workflow = StateGraph(MetaState)
    
    workflow.add_node("planning", planning_node)
    workflow.add_node("orchestration", orchestration_node)
    workflow.add_node("compilation", compilation_node)
    
    workflow.set_entry_point("planning")
    
    workflow.add_conditional_edges(
        "planning",
        should_continue,
        {
            "continue": "orchestration",
            "end": "compilation",
        }
    )
    
    workflow.add_edge("orchestration", "orchestration")
    workflow.add_edge("compilation", END)
    
    return workflow.compile()


class MetaWorkflowRunner:
    """元工作流运行器"""
    
    def __init__(
        self,
        skill_registry: Optional[Dict[str, Any]] = None,
        vault: Optional[Any] = None,
        ollama_url: str = "http://localhost:11434",
        ollama_model: str = "llama3",
    ):
        self.skill_registry = skill_registry or {}
        self.vault = vault
        self.ollama_url = ollama_url
        self.ollama_model = ollama_model
        self.graph = build_meta_workflow(
            skill_registry=self.skill_registry,
            vault=self.vault,
            ollama_url=ollama_url,
            ollama_model=ollama_model,
        )
    
    async def run(self, user_input: str, session_id: str = "", user_id: str = "local") -> Dict[str, Any]:
        """运行工作流"""
        initial_state = MetaState(
            user_input=user_input,
            session_id=session_id,
            user_id=user_id,
        )
        
        result = await self.graph.ainvoke(initial_state)
        
        return {
            "content": result.get("content", ""),
            "task_type": result.get("task_type", ""),
            "plan": result.get("plan", []),
            "thinking_logs": result.get("thinking_logs", []),
            "stage_durations": result.get("stage_durations", {}),
        }
    
    def run_sync(self, user_input: str, session_id: str = "", user_id: str = "local") -> Dict[str, Any]:
        """同步运行工作流"""
        import asyncio
        return asyncio.run(self.run(user_input, session_id, user_id))
