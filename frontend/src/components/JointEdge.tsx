import {
  BaseEdge,
  getSmoothStepPath,
  type EdgeProps,
  EdgeLabelRenderer,
} from '@xyflow/react';
import type { JointType } from '../types';

const JOINT_COLORS: Record<JointType, string> = {
  pipe: '#00ff41',
  fork: '#ffb000',
  switch: '#00ffff',
  loop: '#ff3333',
  buffer: '#a855f7',
  broadcast: '#ec4899',
};

const JOINT_LABELS: Record<JointType, string> = {
  pipe: '→',
  fork: '⑂',
  switch: '⎇',
  loop: '↻',
  buffer: '◉',
  broadcast: '⫸',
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
  const color = JOINT_COLORS[jointType];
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
        style={{
          stroke: color,
          strokeWidth: selected ? 3 : 2,
          strokeDasharray: jointType === 'broadcast' ? '6 3' : undefined,
          filter: selected ? `drop-shadow(0 0 4px ${color})` : undefined,
        }}
      />
      {/* Label badge */}
      <EdgeLabelRenderer>
        <div
          style={{
            position: 'absolute',
            transform: `translate(-50%, -50%) translate(${labelX}px,${labelY}px)`,
            pointerEvents: 'all',
            background: '#0a0a0a',
            color,
            borderColor: color + '66',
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
