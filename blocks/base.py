"""
Base classes for the modular agent block system.
Every block implements this interface for composability.
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Callable
from enum import Enum
import json
from dataclasses import dataclass, field, asdict


class JointType(Enum):
    """Types of connections between blocks"""
    PIPE = "pipe"              # Sequential: A → B
    FORK = "fork"              # Parallel: A ├─ B1 / B2 ─┤ C
    SWITCH = "switch"          # Conditional: A ⎇ if(cond) → B else → C
    LOOP = "loop"              # Retry: A ↻ while(cond)
    BUFFER = "buffer"          # Queue/cache: A → ◉ → B
    BROADCAST = "broadcast"    # Fire-and-forget: A ├┬─ B1 / B2 / B3
    COMBINE = "combine"        # Fan-in: A + B ──► C (waits for both inputs)


# ── Port type system ──────────────────────────────────────────────────────
PORT_TYPES: Dict[str, str] = {
    "text":     "text",
    "messages": "messages",
    "image":    "image",
    "command":  "command",
    "dict":     "dict",
    "any":      "any",
}

# Which source types can connect to which target types
PORT_COMPATIBILITY: Dict[str, set] = {
    "text":     {"text", "any", "messages"},   # text auto-wraps into messages
    "messages": {"messages", "any"},
    "image":    {"image", "any"},
    "command":  {"command", "any"},
    "dict":     {"dict", "any"},
    "any":      {"text", "messages", "image", "command", "dict", "any"},
}


@dataclass
class BlockMetadata:
    """Metadata for visual composer"""
    name: str
    category: str              # input, processing, memory, action, control, output
    description: str
    input_ports: List[str]     # Named input ports
    output_ports: List[str]    # Named output ports
    config_schema: Dict        # JSON schema for configuration
    icon: str = "📦"           # Emoji for UI
    color: str = "#4A90E2"     # Hex color for UI
    port_types: Dict[str, str] = field(default_factory=dict)  # port_name → PORT_TYPES constant


@dataclass
class BlockResult:
    """Standardized output from any block"""
    success: bool
    data: Dict[str, Any]
    metadata: Dict[str, Any] = None
    error: Optional[str] = None
    
    def to_dict(self):
        return asdict(self)


class Block(ABC):
    """Base class for all agent blocks"""
    
    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        self.block_id = block_id
        self.config = config or {}
        self.inputs = {}           # Connected input blocks
        self.outputs = {}          # Connected output blocks
        self.state = {}            # Internal state
        self.metrics = {           # Performance tracking
            "calls": 0,
            "successes": 0,
            "failures": 0,
            "avg_latency": 0.0
        }
    
    @abstractmethod
    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        """
        Main processing logic. Must be implemented by subclasses.
        
        Args:
            inputs: Dict of input port name → data
            
        Returns:
            BlockResult with success, data, metadata
        """
        pass
    
    @abstractmethod
    def metadata(self) -> BlockMetadata:
        """Return metadata for visual composer"""
        pass
    
    def connect(self, 
                output_port: str, 
                target_block: 'Block', 
                target_port: str,
                joint_type: JointType = JointType.PIPE):
        """Connect this block's output to another block's input"""
        if output_port not in self.metadata().output_ports:
            raise ValueError(f"Invalid output port: {output_port}")
        
        if target_port not in target_block.metadata().input_ports:
            raise ValueError(f"Invalid target input port: {target_port}")
        
        connection = {
            "target_block": target_block,
            "target_port": target_port,
            "joint_type": joint_type
        }
        
        if output_port not in self.outputs:
            self.outputs[output_port] = []
        self.outputs[output_port].append(connection)
        
        # Bidirectional link
        if target_port not in target_block.inputs:
            target_block.inputs[target_port] = []
        target_block.inputs[target_port].append({
            "source_block": self,
            "source_port": output_port,
            "joint_type": joint_type
        })
    
    def execute(self, inputs: Dict[str, Any]) -> BlockResult:
        """
        Wrapper around process() that handles metrics and error handling
        """
        import time
        start = time.time()
        self.metrics["calls"] += 1
        
        try:
            result = self.process(inputs)
            if result.success:
                self.metrics["successes"] += 1
            else:
                self.metrics["failures"] += 1
            
            elapsed = time.time() - start
            # Running average latency
            n = self.metrics["calls"]
            self.metrics["avg_latency"] = (
                (self.metrics["avg_latency"] * (n - 1) + elapsed) / n
            )
            
            return result
            
        except Exception as e:
            self.metrics["failures"] += 1
            return BlockResult(
                success=False,
                data={},
                error=str(e),
                metadata={"exception_type": type(e).__name__}
            )
    
    def validate_config(self) -> bool:
        """Validate configuration against schema"""
        # TODO: Implement JSON schema validation
        return True
    
    def reset_metrics(self):
        """Reset performance metrics"""
        self.metrics = {
            "calls": 0,
            "successes": 0,
            "failures": 0,
            "avg_latency": 0.0
        }
    
    def to_dict(self) -> Dict:
        """Serialize block for saving topology"""
        return {
            "block_id": self.block_id,
            "type": self.__class__.__name__,
            "config": self.config,
            "metrics": self.metrics
        }


class Joint:
    """
    Represents a connection between blocks.
    Handles different flow control patterns.
    """

    def __init__(self,
                 joint_type: JointType,
                 source_block: Optional['Block'],
                 source_port: str,
                 target_block: Optional['Block'],
                 target_port: str,
                 condition: Optional[Callable] = None):
        self.joint_type = joint_type
        self.source_block = source_block
        self.source_port = source_port
        self.target_block = target_block
        self.target_port = target_port
        self.condition = condition  # For SWITCH and LOOP
        self._condition_str: str = ""  # Raw expression for simpleeval

    @classmethod
    def from_dict(cls, jdef: dict, source_block: Optional['Block'], target_block: Optional['Block']) -> 'Joint':
        """Construct a Joint from a topology joint definition dict."""
        jtype_str = (jdef.get("jointType") or jdef.get("type", "pipe")).lower()
        try:
            jtype = JointType(jtype_str)
        except ValueError:
            jtype = JointType.PIPE
        joint = cls(
            joint_type=jtype,
            source_block=source_block,
            source_port=jdef.get("sourcePort", ""),
            target_block=target_block,
            target_port=jdef.get("targetPort", "input"),
        )
        joint._condition_str = jdef.get("condition", "")
        return joint

    def route(self, result: 'BlockResult', src_port: str) -> Optional[Any]:
        """
        Extract data for this joint from a BlockResult.
        Returns None to block propagation (SWITCH condition failed).
        Returns the data payload to allow propagation.
        """
        out_data = result.data.get(src_port, result.data) if result.success else {}

        if self.joint_type == JointType.SWITCH:
            cond = self._condition_str or ""
            if not cond:
                return out_data  # no condition — always pass
            try:
                from simpleeval import simple_eval
                passed = bool(simple_eval(cond, names={"data": out_data, "result": result}))
            except Exception:
                passed = False  # fail-safe: block on error
            return out_data if passed else None

        # PIPE / FORK / BROADCAST / BUFFER / LOOP / COMBINE — always pass
        return out_data

    def should_execute(self, data: Dict[str, Any]) -> bool:
        """Check if this joint should pass data through (legacy helper)."""
        if self.joint_type == JointType.SWITCH:
            if self.condition:
                return self.condition(data)
            if self._condition_str:
                try:
                    from simpleeval import simple_eval
                    return bool(simple_eval(self._condition_str, names={"data": data}))
                except Exception:
                    return False
            return True
        return True

    def to_dict(self) -> Dict:
        src = f"{self.source_block.block_id}.{self.source_port}" if self.source_block else self.source_port
        tgt = f"{self.target_block.block_id}.{self.target_port}" if self.target_block else self.target_port
        return {
            "joint_type": self.joint_type.value,
            "source": src,
            "target": tgt,
        }


class BlockRegistry:
    """Registry of available block types"""
    
    _blocks = {}
    
    @classmethod
    def register(cls, block_class: type):
        """Decorator to register a block class"""
        cls._blocks[block_class.__name__] = block_class
        return block_class
    
    @classmethod
    def get(cls, block_type: str) -> type:
        """Get a block class by name"""
        if block_type not in cls._blocks:
            raise ValueError(f"Unknown block type: {block_type}")
        return cls._blocks[block_type]
    
    @classmethod
    def list_blocks(cls) -> List[str]:
        """List all registered block types"""
        return list(cls._blocks.keys())
    
    @classmethod
    def create_block(cls, block_type: str, block_id: str, config: Dict = None) -> Block:
        """Factory method to create a block instance"""
        block_class = cls.get(block_type)
        return block_class(block_id, config)
