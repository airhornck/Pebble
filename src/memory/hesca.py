"""
HESCA Memory System - High-Efficiency Streaming Cognitive Architecture
高能效·流式认知架构记忆系统

核心设计原则：
1. 双模型策略：主模型(昂贵) + 微模型(便宜/本地)
2. 三层混合存储：L1 原始日志、L2 结构化图谱、L3 语义摘要
3. 动态上下文构建：按需加载最小上下文
4. 异步自我进化：后台反思维护
5. 安全优先：保留加密存储

保持与现有 Vault 的兼容性。
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from src.utils.crypto import decrypt_ciphertext, derive_key_from_password, encrypt_plaintext


class IntentType(Enum):
    """意图类型 - 决定加载多少记忆"""
    FACT_QUERY = "fact_query"        # 事实查询 -> 只查 L2
    COMPLEX_REASONING = "complex_reasoning"  # 复杂推理 -> 查 L2 + L3
    CASUAL = "casual"                # 闲聊 -> 只加载画像
    CREATIVE = "creative"           # 创意 -> 加载偏好
    UNKNOWN = "unknown"


@dataclass
class AtomicFact:
    """原子事实 - 微模型输出的结构化数据"""
    id: str = ""
    type: str = ""           # event, person, preference, location, etc.
    key: str = ""            # 事实键
    value: str = ""          # 事实值
    entities: List[str] = field(default_factory=list)  # 关联实体
    source: str = ""         # 来源
    timestamp: str = ""      # 时间戳
    fingerprint: str = ""     # 内容指纹，用于去重


@dataclass
class UserProfile:
    """用户画像 - 常驻内存的高频访问数据"""
    name: str = ""
    email: str = ""
    preferences: Dict[str, str] = field(default_factory=dict)
    recent_topics: List[str] = field(default_factory=list)
    communication_style: str = "friendly"


@dataclass
class ContextChunk:
    """动态检索出的上下文块"""
    layer: str          # L1/L2/L3
    content: str        # 内容
    relevance: float    # 相关度 0-1
    fingerprint: str    # 指纹


class L1RawLogs:
    """
    L1: 原始日志 (冷存储)
    - 格式：按天分割的纯文本文件
    - 策略：除非明确搜索"原话"，否则永远不被读取
    """
    
    def __init__(self, base_path: Path):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
    
    def _get_log_path(self, date: Optional[datetime] = None) -> Path:
        dt = date or datetime.now(timezone.utc)
        return self.base_path / f"raw_{dt.strftime('%Y%m%d')}.txt"
    
    def append(self, text: str, metadata: Optional[Dict] = None) -> None:
        """追加原始日志"""
        path = self._get_log_path()
        timestamp = datetime.now(timezone.utc).isoformat()
        entry = json.dumps({
            "timestamp": timestamp,
            "text": text,
            "metadata": metadata or {}
        }, ensure_ascii=False)
        with open(path, "a", encoding="utf-8") as f:
            f.write(entry + "\n")
    
    def search(self, query: str, limit: int = 10) -> List[Dict]:
        """搜索原始日志 (仅当用户明确要求时调用)"""
        results = []
        for path in sorted(self.base_path.glob("raw_*.txt"), reverse=True)[:7]:
            try:
                for line in open(path, encoding="utf-8"):
                    if query.lower() in line.lower():
                        results.append(json.loads(line))
                        if len(results) >= limit:
                            return results
            except Exception:
                continue
        return results


class L2GraphStore:
    """
    L2: 结构化图谱 (热数据)
    - 格式：SQLite 图数据库
    - 优势：SQL 查询，Token 消耗为 0
    """
    
    def __init__(self, db_path: Path, key: bytes):
        self.db_path = Path(db_path)
        self._key = key
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
    
    def _init_db(self) -> None:
        with sqlite3.connect(str(self.db_path)) as con:
            con.execute("""
                CREATE TABLE IF NOT EXISTS entities (
                    id TEXT PRIMARY KEY,
                    type TEXT NOT NULL,
                    name TEXT NOT NULL,
                    properties TEXT,
                    created_at TEXT,
                    updated_at TEXT
                )
            """)
            con.execute("""
                CREATE TABLE IF NOT EXISTS facts (
                    id TEXT PRIMARY KEY,
                    entity_id TEXT,
                    fact_type TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    fingerprint TEXT,
                    source TEXT,
                    created_at TEXT,
                    FOREIGN KEY (entity_id) REFERENCES entities(id)
                )
            """)
            con.execute("""
                CREATE TABLE IF NOT EXISTS relations (
                    id TEXT PRIMARY KEY,
                    from_entity TEXT NOT NULL,
                    to_entity TEXT NOT NULL,
                    relation_type TEXT NOT NULL,
                    properties TEXT,
                    created_at TEXT
                )
            """)
            con.execute("""
                CREATE INDEX IF NOT EXISTS idx_facts_type ON facts(fact_type)
            """)
            con.execute("""
                CREATE INDEX IF NOT EXISTS idx_facts_key ON facts(key)
            """)
            con.execute("""
                CREATE INDEX IF NOT EXISTS idx_entities_type ON entities(type)
            """)
    
    def _encrypt_value(self, value: str) -> bytes:
        return encrypt_plaintext(value, self._key)
    
    def _decrypt_value(self, encrypted: bytes) -> str:
        return decrypt_ciphertext(encrypted, self._key)
    
    def _generate_id(self) -> str:
        return hashlib.sha256(str(time.time()).encode()).hexdigest()[:16]
    
    def upsert_fact(self, fact: AtomicFact) -> None:
        """插入或更新原子事实"""
        if not fact.id:
            fact.id = self._generate_id()
        if not fact.timestamp:
            fact.timestamp = datetime.now(timezone.utc).isoformat()
        if not fact.fingerprint:
            fact.fingerprint = hashlib.md5(f"{fact.key}:{fact.value}".encode()).hexdigest()
        
        encrypted_value = self._encrypt_value(fact.value)
        
        with sqlite3.connect(str(self.db_path)) as con:
            con.execute("""
                INSERT OR REPLACE INTO facts 
                (id, fact_type, key, value, fingerprint, source, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (fact.id, fact.type, fact.key, encrypted_value, fact.fingerprint, fact.source, fact.timestamp))
    
    def query_facts(self, query: str, limit: int = 5) -> List[Dict]:
        """语义查询 - 实际上是基于关键词的精确查询"""
        results = []
        with sqlite3.connect(str(self.db_path)) as con:
            cur = con.execute("""
                SELECT id, fact_type, key, value, fingerprint, source, created_at
                FROM facts
                WHERE key LIKE ? OR fact_type LIKE ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (f"%{query}%", f"%{query}%", limit))
            
            for row in cur:
                try:
                    value = self._decrypt_value(row[3])
                except Exception:
                    value = row[3]
                results.append({
                    "id": row[0],
                    "type": row[1],
                    "key": row[2],
                    "value": value,
                    "fingerprint": row[4],
                    "source": row[5],
                    "created_at": row[6]
                })
        return results
    
    def query_by_entity(self, entity_name: str, limit: int = 10) -> List[Dict]:
        """按实体查询相关事实"""
        results = []
        with sqlite3.connect(str(self.db_path)) as con:
            cur = con.execute("""
                SELECT f.id, f.fact_type, f.key, f.value, f.fingerprint, f.created_at
                FROM facts f
                JOIN entities e ON f.entity_id = e.id
                WHERE e.name LIKE ?
                ORDER BY f.created_at DESC
                LIMIT ?
            """, (f"%{entity_name}%", limit))
            
            for row in cur:
                try:
                    value = self._decrypt_value(row[3])
                except Exception:
                    value = row[3]
                results.append({
                    "id": row[0],
                    "type": row[1],
                    "key": row[2],
                    "value": value,
                    "fingerprint": row[4],
                    "created_at": row[5]
                })
        return results
    
    def get_fact_by_key(self, key: str) -> Optional[Dict]:
        """精确查询单个事实"""
        with sqlite3.connect(str(self.db_path)) as con:
            cur = con.execute("""
                SELECT id, fact_type, key, value, fingerprint, created_at
                FROM facts
                WHERE key = ?
                LIMIT 1
            """, (key,))
            row = cur.fetchone()
            if row:
                try:
                    value = self._decrypt_value(row[3])
                except Exception:
                    value = row[3]
                return {
                    "id": row[0],
                    "type": row[1],
                    "key": row[2],
                    "value": value,
                    "fingerprint": row[4],
                    "created_at": row[5]
                }
        return None


class L3SummaryStore:
    """
    L3: 语义摘要 (温数据)
    - 格式：带版本控制的 Markdown 文件
    - 优化：每个摘要块包含 fingerprint，内容未变则跳过
    """
    
    def __init__(self, base_path: Path):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
        self.index_file = self.base_path / "summary_index.json"
        self._load_index()
    
    def _load_index(self) -> None:
        if self.index_file.exists():
            self.index = json.loads(self.index_file.read_text(encoding="utf-8"))
        else:
            self.index = {"summaries": {}}
    
    def _save_index(self) -> None:
        self.index_file.write_text(json.dumps(self.index, ensure_ascii=False, indent=2), encoding="utf-8")
    
    def _compute_fingerprint(self, content: str) -> str:
        return hashlib.md5(content.encode()).hexdigest()
    
    def upsert_summary(self, topic: str, content: str, metadata: Optional[Dict] = None) -> None:
        """插入或更新摘要"""
        fingerprint = self._compute_fingerprint(content)
        
        existing = self.index["summaries"].get(topic, {})
        if existing.get("fingerprint") == fingerprint:
            return
        
        summary_file = self.base_path / f"{topic}.md"
        summary_file.write_text(content, encoding="utf-8")
        
        self.index["summaries"][topic] = {
            "fingerprint": fingerprint,
            "file": f"{topic}.md",
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "metadata": metadata or {}
        }
        self._save_index()
    
    def get_summary(self, topic: str) -> Optional[str]:
        """获取摘要"""
        info = self.index["summaries"].get(topic)
        if not info:
            return None
        
        summary_file = self.base_path / info["file"]
        if summary_file.exists():
            content = summary_file.read_text(encoding="utf-8")
            current_fp = self._compute_fingerprint(content)
            if current_fp == info["fingerprint"]:
                return content
        return None
    
    def search_summaries(self, query: str, limit: int = 3) -> List[Dict]:
        """搜索相关摘要"""
        results = []
        query_lower = query.lower()
        
        for topic, info in self.index["summaries"].items():
            if query_lower in topic.lower():
                content = self.get_summary(topic)
                if content:
                    results.append({
                        "topic": topic,
                        "content": content,
                        "fingerprint": info["fingerprint"],
                        "updated_at": info["updated_at"]
                    })
                    if len(results) >= limit:
                        break
        
        return results
    
    def get_all_topics(self) -> List[str]:
        """获取所有摘要主题"""
        return list(self.index["summaries"].keys())


class MicroExtractor:
    """
    感知层：微模型提取器
    - 使用本地小模型或低成本模型
    - 输出 JSON 格式原子事实
    - 极低 Token 消耗
    """
    
    def __init__(self, ollama_url: str = "http://localhost:11434", model: str = "phi3"):
        self.ollama_url = ollama_url
        self.model = model
    
    async def extract_facts(self, text: str) -> List[AtomicFact]:
        """从文本中提取原子事实"""
        prompt = f"""从以下文本中提取原子事实，以 JSON 数组格式输出。
每个事实包含：type(类型), key(键), value(值), entities(关联实体数组)。

只输出 JSON，不要其他内容。

文本：{text}

示例输出：
[{{"type": "event", "key": "meeting_with", "value": "张三", "entities": ["张三"]}}]"""
        
        try:
            import requests
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={"model": self.model, "prompt": prompt, "stream": False},
                timeout=30
            )
            if response.status_code == 200:
                result = response.json().get("response", "")
                facts = self._parse_json(result)
                return facts
        except Exception:
            pass
        
        return self._fallback_extract(text)
    
    def _parse_json(self, text: str) -> List[AtomicFact]:
        """解析 JSON 输出"""
        try:
            data = json.loads(text)
            facts = []
            for item in data:
                fact = AtomicFact(
                    type=item.get("type", ""),
                    key=item.get("key", ""),
                    value=item.get("value", ""),
                    entities=item.get("entities", [])
                )
                facts.append(fact)
            return facts
        except Exception:
            return []
    
    def _fallback_extract(self, text: str) -> List[AtomicFact]:
        """备用提取 - 正则匹配"""
        facts = []
        
        patterns = [
            (r"我叫(.+)", "person", "name"),
            (r"我的名字是(.+)", "person", "name"),
            (r"我喜欢(.+)", "preference", "like"),
            (r"我在(.+)工作", "location", "workplace"),
            (r"我是(.+)", "identity", "role"),
        ]
        
        for pattern, fact_type, key in patterns:
            match = re.search(pattern, text)
            if match:
                facts.append(AtomicFact(
                    type=fact_type,
                    key=key,
                    value=match.group(1).strip(),
                    entities=[match.group(1).strip()]
                ))
        
        return facts
    
    async def classify_intent(self, text: str) -> IntentType:
        """意图分类 - 决定加载多少记忆"""
        text_lower = text.lower()
        
        fact_patterns = ["在哪里", "是谁", "什么是", "多少", "什么时候", "我的生日", "我的手机", "我的邮箱"]
        if any(p in text_lower for p in fact_patterns):
            return IntentType.FACT_QUERY
        
        complex_patterns = ["根据", "规划", "建议", "分析", "比较", "为什么", "怎么做"]
        if any(p in text_lower for p in complex_patterns):
            return IntentType.COMPLEX_REASONING
        
        creative_patterns = ["写", "创作", "设计", "生成", "画"]
        if any(p in text_lower for p in creative_patterns):
            return IntentType.CREATIVE
        
        casual_patterns = ["你好", "嗨", "天气", "吃饭", "休息"]
        if any(p in text_lower for p in casual_patterns):
            return IntentType.CASUAL
        
        return IntentType.UNKNOWN
    
    async def refine_context(self, chunks: List[str], query: str) -> List[str]:
        """二次压缩 - 判断哪些 chunks 最相关"""
        if len(chunks) <= 3:
            return chunks
        
        prompt = f"""判断以下上下文片段与问题的相关性，选择最相关的 3 个。
只返回选择的片段编号（1-{len(chunks)}），用逗号分隔。

问题：{query}

片段：
{chr(10).join([f'{i+1}. {c[:200]}' for i, c in enumerate(chunks)])}"""
        
        try:
            import requests
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={"model": self.model, "prompt": prompt, "stream": False},
                timeout=30
            )
            if response.status_code == 200:
                result = response.json().get("response", "")
                indices = [int(i.strip()) - 1 for i in result.split(",") if i.strip().isdigit()]
                return [chunks[i] for i in indices if i < len(chunks)]
        except Exception:
            pass
        
        return chunks[:3]


class ReflectionAgent:
    """
    反思层：异步自我进化
    - 闲时任务：合并、去重、冲突检测
    - 遗忘机制：低频摘要归档到 L1
    """
    
    def __init__(
        self,
        l2: L2GraphStore,
        l3: L3SummaryStore,
        l1: L1RawLogs,
        ollama_url: str = "http://localhost:11434",
        model: str = "phi3"
    ):
        self.l2 = l2
        self.l3 = l3
        self.l1 = l1
        self.ollama_url = ollama_url
        self.model = model
        self._running = False
        self._lock = threading.Lock()
    
    def start(self, interval_hours: int = 6) -> None:
        """启动后台反思任务"""
        with self._lock:
            if self._running:
                return
            self._running = True
        
        def run_loop():
            while self._running:
                time.sleep(interval_hours * 3600)
                if self._running:
                    asyncio.run(self._reflect())
        
        thread = threading.Thread(target=run_loop, daemon=True)
        thread.start()
    
    def stop(self) -> None:
        """停止后台反思"""
        with self._lock:
            self._running = False
    
    async def _reflect(self) -> None:
        """执行反思任务"""
        try:
            await self._merge_summaries()
            await self._detect_conflicts()
            await self._archive_old_summaries()
        except Exception as e:
            print(f"Reflection error: {e}")
    
    async def _merge_summaries(self) -> None:
        """合并相似摘要"""
        topics = self.l3.get_all_topics()
        
        if len(topics) < 2:
            return
        
        for i, topic1 in enumerate(topics):
            content1 = self.l3.get_summary(topic1)
            if not content1:
                continue
            
            for topic2 in topics[i+1:]:
                content2 = self.l3.get_summary(topic2)
                if not content2:
                    continue
                
                if self._topics_similar(topic1, topic2):
                    merged = f"{content1}\n\n{content2}"
                    self.l3.upsert_summary(topic1, merged[:500])
    
    def _topics_similar(self, t1: str, t2: str) -> bool:
        """判断主题是否相似"""
        return len(set(t1.lower()) & set(t2.lower())) >= min(len(t1), len(t2)) * 0.5
    
    async def _detect_conflicts(self) -> None:
        """检测冲突事实"""
        facts = self.l2.query_facts("", limit=100)
        
        key_values: Dict[str, List[str]] = {}
        for fact in facts:
            key = fact.get("key", "")
            value = fact.get("value", "")
            if key:
                key_values.setdefault(key, []).append(value)
        
        conflicts = []
        for key, values in key_values.items():
            unique_values = set(values)
            if len(unique_values) > 1:
                conflicts.append({
                    "key": key,
                    "values": list(unique_values),
                    "conflict": True
                })
        
        if conflicts:
            print(f"Detected {len(conflicts)} potential conflicts")
    
    async def _archive_old_summaries(self) -> None:
        """归档低频访问的摘要"""
        topics = self.l3.get_all_topics()
        
        now = datetime.now(timezone.utc)
        for topic in topics[:5]:
            content = self.l3.get_summary(topic)
            if content:
                self.l1.append(f"[Archived Summary: {topic}]\n{content}", {"type": "archive", "topic": topic})
                self.l3.upsert_summary(topic, "[已归档 - 详情见原始日志]")


class HESCAMemory:
    """
    HESCA 记忆系统主类
    
    四层架构：
    1. Perception (感知层): MicroExtractor - 流式原子提取
    2. Storage (存储层): L1 + L2 + L3 混合存储
    3. Orchestration (编排层): 动态上下文构建
    4. Reflection (反思层): ReflectionAgent - 异步进化
    """
    
    def __init__(
        self,
        base_path: Path,
        vault_password: str,
        ollama_url: str = "http://localhost:11434",
        micro_model: str = "phi3",
        enable_reflection: bool = True
    ):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
        
        key, _ = derive_key_from_password(vault_password, b"hesca_salt")
        
        self.l1 = L1RawLogs(self.base_path / "l1_raw")
        self.l2 = L2GraphStore(self.base_path / "l2_graph.db", key)
        self.l3 = L3SummaryStore(self.base_path / "l3_summary")
        
        self.extractor = MicroExtractor(ollama_url, micro_model)
        
        self.user_profile = UserProfile()
        
        self._load_user_profile()
        
        self.reflection = ReflectionAgent(self.l2, self.l3, self.l1, ollama_url, micro_model)
        if enable_reflection:
            self.reflection.start()
    
    def _load_user_profile(self) -> None:
        """加载用户画像"""
        profile_data = self.l2.get_fact_by_key("user_profile")
        if profile_data:
            try:
                data = json.loads(profile_data.get("value", "{}"))
                self.user_profile.name = data.get("name", "")
                self.user_profile.email = data.get("email", "")
                self.user_profile.preferences = data.get("preferences", {})
                self.user_profile.communication_style = data.get("style", "friendly")
            except Exception:
                pass
    
    def _save_user_profile(self) -> None:
        """保存用户画像"""
        data = json.dumps({
            "name": self.user_profile.name,
            "email": self.user_profile.email,
            "preferences": self.user_profile.preferences,
            "style": self.user_profile.communication_style
        }, ensure_ascii=False)
        
        fact = AtomicFact(
            type="profile",
            key="user_profile",
            value=data,
            entities=[self.user_profile.name] if self.user_profile.name else []
        )
        self.l2.upsert_fact(fact)
    
    async def remember(self, text: str, source: str = "user") -> List[AtomicFact]:
        """
        感知层：记住新信息
        - 微模型提取原子事实
        - 存入 L2 图谱
        """
        facts = await self.extractor.extract_facts(text)
        
        for fact in facts:
            fact.source = source
            self.l2.upsert_fact(fact)
        
        self.l1.append(text, {"source": source, "facts_count": len(facts)})
        
        return facts
    
    async def retrieve(self, query: str) -> List[ContextChunk]:
        """
        编排层：动态检索上下文
        - 意图分类
        - 按需加载
        - 二次压缩
        """
        intent = await self.extractor.classify_intent(query)
        
        chunks: List[ContextChunk] = []
        
        if intent == IntentType.FACT_QUERY:
            facts = self.l2.query_facts(query, limit=3)
            for fact in facts:
                chunks.append(ContextChunk(
                    layer="L2",
                    content=f"{fact['key']}: {fact['value']}",
                    relevance=0.9,
                    fingerprint=fact.get("fingerprint", "")
                ))
        
        elif intent == IntentType.COMPLEX_REASONING:
            facts = self.l2.query_facts(query, limit=5)
            for fact in facts:
                chunks.append(ContextChunk(
                    layer="L2",
                    content=f"{fact['key']}: {fact['value']}",
                    relevance=0.8,
                    fingerprint=fact.get("fingerprint", "")
                ))
            
            summaries = self.l3.search_summaries(query, limit=3)
            for summary in summaries:
                chunks.append(ContextChunk(
                    layer="L3",
                    content=summary["content"],
                    relevance=0.7,
                    fingerprint=summary.get("fingerprint", "")
                ))
            
            if chunks:
                contents = [c.content for c in chunks]
                refined = await self.extractor.refine_context(contents, query)
                chunks = [ContextChunk(
                    layer=c.layer,
                    content=refined[i] if i < len(refined) else c.content,
                    relevance=c.relevance,
                    fingerprint=c.fingerprint
                ) for i, c in enumerate(chunks[:5])]
        
        elif intent == IntentType.CASUAL:
            profile = self.user_profile.get_summary()
            if profile:
                chunks.append(ContextChunk(
                    layer="profile",
                    content=profile,
                    relevance=1.0,
                    fingerprint=""
                ))
        
        elif intent == IntentType.CREATIVE:
            prefs = json.dumps(self.user_profile.preferences, ensure_ascii=False)
            chunks.append(ContextChunk(
                layer="preferences",
                content=prefs,
                relevance=0.8,
                fingerprint=""
            ))
        
        return chunks
    
    def build_context(self, query: str, retrieved_chunks: List[ContextChunk]) -> str:
        """构建最终上下文"""
        profile = self.user_profile.get_summary()
        
        context_parts = [
            f"User Profile: {profile or 'Unknown'}",
            "Relevant Context (Only what is needed):",
        ]
        
        for chunk in retrieved_chunks[:3]:
            context_parts.append(f"[{chunk.layer}] {chunk.content}")
        
        context_parts.append(f"User: {query}")
        
        return "\n\n".join(context_parts)
    
    def update_profile(self, **kwargs) -> None:
        """更新用户画像"""
        if "name" in kwargs:
            self.user_profile.name = kwargs["name"]
        if "email" in kwargs:
            self.user_profile.email = kwargs["email"]
        if "preferences" in kwargs:
            self.user_profile.preferences.update(kwargs["preferences"])
        
        self._save_user_profile()
    
    def close(self) -> None:
        """关闭系统"""
        self.reflection.stop()
    
    @classmethod
    def from_vault_password(
        cls,
        vault_password: str,
        ollama_url: str = "http://localhost:11434"
    ) -> "HESCAMemory":
        """从 Vault 密码创建 - 兼容现有设计"""
        from src.config.schema import PEBBLE_HOME
        
        base_path = PEBBLE_HOME / "hesca_memory"
        return cls(base_path, vault_password, ollama_url)


def create_hesca_memory(vault_password: str, ollama_url: str = "http://localhost:11434") -> HESCAMemory:
    """工厂函数"""
    return HESCAMemory.from_vault_password(vault_password, ollama_url)
