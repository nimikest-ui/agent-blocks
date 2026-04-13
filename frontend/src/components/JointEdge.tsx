import {
  BaseEdge,
  getSmoothStepPath,
  type EdgeProps,
  EdgeLabelRenderer,
} from '@xyflow/react';
import type { JointType } from '../types';
import { useStore } from '../store';

const JOINT_COLORS: Record<JointType, string> = {
  pipe: '#00ff41',
  fork: '#ffb000',
  switch: '#00ffff',
  loop: '#ff3333',
  buffer: '#a855f7',
  broadcast: '#ec4899',
};

const JOINT_LABELS: Record<JointType, string> = {
  pipe: '─',
  fork: '⑂',
  switch: '⎇',
  loop: '↻',
  buffer: '◉',
  broadcast: '≫',
};

export default function JointEdge(props: EdgeProps) {
  const {
    id,
    sourceX,
    sourceY,
    targetX,
    targetY,
    sourcePosition,
    targetPosition,
    data,
    selected,
  } = props;

  const jointType = ((data?.jointType as JointType) ?? 'pipe');
  const focusJointId = useStore((s) => s.focusJointId);
  const isFocused = focusJointId === id;
  const color = JOINT_COLORS[jointType];
  const alertColor = '#ff3333';
  const activeColor = isFocused ? alertColor : color;
  const label = JOINT_LABELS[jointType];

  const [edgePath, labelX, labelY] = getSmoothStepPath({
    sourceX,
    sourceY,
    targetX,
    targetY,
    sourcePosition,
    targetPosition,
    borderRadius: 16,
  });

  return (
    <>
      <BaseEdge
        id={id}
        path={edgePath}
        markerEnd={`url(#arrowhead-${id})`}
        style={{
          stroke: activeColor,
          strokeWidth: isFocused ? 4 : selected ? 3 : 2,
          strokeDasharray: isFocused ? '8 4' : jointType === 'broadcast' ? '6 3' : undefined,
          filter: isFocused
            ? `drop-shadow(0 0 8px ${alertColor}) drop-shadow(0 0 16px ${alertColor}80)`
            : selected
              ? `drop-shadow(0 0 4px ${color})`
              : undefined,
          animation: isFocused ? 'joint-alert-pulse 0.6s ease-in-out infinite alternate' : undefined,
        }}
      />
      <defs>
        <marker
          id={`arrowhead-${id}`}
          markerWidth="8"
          markerHeight="8"
          refX="6"
          refY="3"
          orient="auto"
        >
          <path d="M0,0 L0,6 L8,3 z" fill={activeColor} />
        </marker>
      </defs>
      {/* Label badge */}
      <EdgeLabelRenderer>
        <div
          style={{
            position: 'absolute',
            transform: `translate(-50%, -50%) translate(${labelX}px,${labelY}px)`,
            pointerEvents: 'all',
            background: '#0a0a0a',
            color: activeColor,
            borderColor: activeColor + '66',
            fontSize: '10px',
            width: '20px',
            height: '20px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            borderRadius: '50%',
            fontWeight: 'bold',
            border: `1px solid ${color}66`,
          }}
          title={jointType.toUpperCase()}
        >
          {label}
        </div>
      </EdgeLabelRenderer>
    </>
  );
}
