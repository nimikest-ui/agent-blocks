/* ── Blueprint Ghost Overlay ────────────────────────────────────────── */
import { useStore } from '../store';

/**
 * Renders semi-transparent "ghost" nodes on the canvas showing
 * where blocks should be placed for the active blueprint template.
 * Users can see the target positions and then load the full template.
 */
export default function BlueprintOverlay() {
  const { activeBlueprint, nodes } = useStore();

  if (!activeBlueprint) return null;

  // Find which blueprint blocks are already placed (by type)
  const placedTypes = new Set(nodes.map((n) => n.data?.blockType as string));

  return (
    <div className="absolute inset-0 pointer-events-none z-10">
      {activeBlueprint.blocks.map((block) => {
        const isPlaced = placedTypes.has(block.type);
        return (
          <div
            key={block.id}
            className="absolute blueprint-ghost"
            style={{
              left: block.position.x,
              top: block.position.y,
              width: 180,
              minHeight: 60,
              borderRadius: 6,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              padding: '8px',
              opacity: isPlaced ? 0.05 : undefined,
            }}
          >
            <div className="text-xs text-phosphor-dim font-bold uppercase tracking-wider">
              {block.type.replace(/Block$/, '')}
            </div>
            <div className="text-[9px] text-terminal-muted mt-1">
              {block.id}
            </div>
            {isPlaced && (
              <div className="text-[9px] text-phosphor mt-1">✓ placed</div>
            )}
          </div>
        );
      })}

      {/* Joints as ghost lines */}
      <svg className="absolute inset-0 w-full h-full" style={{ overflow: 'visible' }}>
        {activeBlueprint.joints.map((joint) => {
          const src = activeBlueprint.blocks.find((b) => b.id === joint.source);
          const tgt = activeBlueprint.blocks.find((b) => b.id === joint.target);
          if (!src || !tgt) return null;
          return (
            <line
              key={joint.id}
              x1={src.position.x + 180}
              y1={src.position.y + 30}
              x2={tgt.position.x}
              y2={tgt.position.y + 30}
              stroke="#00ff4122"
              strokeWidth={2}
              strokeDasharray="8 6"
            />
          );
        })}
      </svg>
    </div>
  );
}
