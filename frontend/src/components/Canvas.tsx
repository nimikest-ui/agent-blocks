import { useCallback, useEffect, useRef } from 'react';
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  BackgroundVariant,
  reconnectEdge,
  useReactFlow,
  type NodeTypes,
  type EdgeTypes,
  type Connection,
  type Edge,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';

import { useStore } from '../store';
import BlockNode from './BlockNode';
import JointEdge from './JointEdge';
import BlueprintOverlay from './BlueprintOverlay';

const nodeTypes: NodeTypes = {
  blockNode: BlockNode,
};

const edgeTypes: EdgeTypes = {
  joint: JointEdge,
};

/* ── Focus handler: pans canvas to focused block or joint ─────────────── */
function FocusHandler() {
  const focusBlockId = useStore((s) => s.focusBlockId);
  const focusJointId = useStore((s) => s.focusJointId);
  const clearFocusBlock = useStore((s) => s.clearFocusBlock);
  const clearFocusJoint = useStore((s) => s.clearFocusJoint);
  const edges = useStore((s) => s.edges);
  const { fitView } = useReactFlow();

  useEffect(() => {
    if (!focusBlockId && !focusJointId) return;
    const t = setTimeout(() => {
      if (focusBlockId) {
        fitView({ nodes: [{ id: focusBlockId }], duration: 500, padding: 0.6, maxZoom: 1.5 });
        clearFocusBlock();
      } else if (focusJointId) {
        const edge = edges.find((e) => e.id === focusJointId);
        if (edge) {
          fitView({
            nodes: [{ id: edge.source }, { id: edge.target }],
            duration: 500,
            padding: 0.4,
            maxZoom: 1.5,
          });
        }
        // Keep focusJointId set for 2s so the glow stays visible, then clear
        setTimeout(() => clearFocusJoint(), 2000);
      }
    }, 50);
    return () => clearTimeout(t);
  }, [focusBlockId, focusJointId, fitView, clearFocusBlock, clearFocusJoint, edges]);

  return null;
}

export default function Canvas() {
  const {
    nodes,
    edges,
    onNodesChange,
    onEdgesChange,
    onConnect,
    setSelectedNodeId,
    addBlock,
    activeBlueprint,
  } = useStore();

  const reactFlowRef = useRef<HTMLDivElement>(null);

  /* Reconnect edge by dragging its endpoint to a new handle */
  const onReconnect = useCallback(
    (oldEdge: Edge, newConnection: Connection) => {
      const updated = reconnectEdge(oldEdge, newConnection, edges);
      useStore.setState({ edges: updated });
    },
    [edges],
  );

  /* Double-click an edge to delete it */
  const onEdgeDoubleClick = useCallback(
    (_: React.MouseEvent, edge: Edge) => {
      useStore.setState((s) => ({ edges: s.edges.filter((e) => e.id !== edge.id) }));
    },
    [],
  );

  /* Handle node click → select */
  const onNodeClick = useCallback(
    (_: React.MouseEvent, node: { id: string }) => {
      setSelectedNodeId(node.id);
    },
    [setSelectedNodeId],
  );

  /* Deselect on pane click */
  const onPaneClick = useCallback(() => {
    setSelectedNodeId(null);
  }, [setSelectedNodeId]);

  /* Handle drop from palette */
  const onDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
  }, []);

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      const type = e.dataTransfer.getData('application/agent-block');
      if (!type) return;

      // Get position relative to the flow
      const bounds = reactFlowRef.current?.getBoundingClientRect();
      if (!bounds) return;
      const position = {
        x: e.clientX - bounds.left - 90,
        y: e.clientY - bounds.top - 30,
      };
      addBlock(type, position);
    },
    [addBlock],
  );

  return (
    <div ref={reactFlowRef} className="flex-1 relative">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={onConnect}
        onReconnect={onReconnect}
        onEdgeDoubleClick={onEdgeDoubleClick}
        onNodeClick={onNodeClick}
        onPaneClick={onPaneClick}
        onDragOver={onDragOver}
        onDrop={onDrop}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        defaultEdgeOptions={{ type: 'joint', reconnectable: true }}
        fitView
        snapToGrid
        snapGrid={[16, 16]}
        deleteKeyCode={['Delete', 'Backspace']}
        minZoom={0.2}
        maxZoom={3}
        proOptions={{ hideAttribution: true }}
      >
        <Background
          variant={BackgroundVariant.Dots}
          gap={16}
          size={1}
          color="#1a1a1a"
        />
        <Controls
          showInteractive={false}
          position="bottom-right"
        />
        <MiniMap
          nodeColor={(n) => {
            const meta = n.data?.meta as { color?: string } | undefined;
            return meta?.color ?? '#333';
          }}
          position="bottom-left"
          pannable
          zoomable
        />
        <FocusHandler />
      </ReactFlow>

      {/* Blueprint ghost overlay */}
      {activeBlueprint && <BlueprintOverlay />}
    </div>
  );
}
