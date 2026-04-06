import { useCallback, useEffect, useRef, useState } from 'react';
import { Radio, SkipForward, Volume2, VolumeX, X } from 'lucide-react';
import { radio, STATIONS } from '../utils/synthEngine';

/**
 * MidiRadio — floating retro synth radio widget.
 *
 * Procedurally generates endless calming electro-space-retro game music
 * using the Web Audio API.  No external audio files.
 */
export default function MidiRadio() {
  const [open, setOpen] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [stationIdx, setStationIdx] = useState(0);
  const [vol, setVol] = useState(0.35);
  const [muted, setMuted] = useState(false);
  const prevVol = useRef(vol);

  /* keep synth in sync */
  useEffect(() => { radio.setVolume(muted ? 0 : vol); }, [vol, muted]);

  const togglePlay = useCallback(async () => {
    if (playing) {
      radio.stop();
      setPlaying(false);
    } else {
      await radio.start();
      setPlaying(true);
    }
  }, [playing]);

  const nextStation = useCallback(() => {
    const next = (stationIdx + 1) % STATIONS.length;
    setStationIdx(next);
    radio.setStation(next);
  }, [stationIdx]);

  const toggleMute = useCallback(() => {
    if (muted) {
      setMuted(false);
      setVol(prevVol.current || 0.35);
    } else {
      prevVol.current = vol;
      setMuted(true);
    }
  }, [muted, vol]);

  const station = STATIONS[stationIdx];

  /* ── collapsed: just a tiny radio icon ─────────────────────────── */
  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className="relative flex items-center justify-center"
        title="MIDI Radio"
        style={{
          width: 28,
          height: 28,
          background: playing ? 'rgba(0,255,65,0.12)' : 'transparent',
          border: `1px solid ${playing ? '#00ff41' : '#333'}`,
          borderRadius: 4,
          color: playing ? station.color : '#666',
          cursor: 'pointer',
          transition: 'all .2s',
        }}
      >
        <Radio size={13} />
        {playing && (
          <span
            style={{
              position: 'absolute',
              top: 2,
              right: 2,
              width: 4,
              height: 4,
              borderRadius: '50%',
              background: station.color,
              boxShadow: `0 0 4px ${station.color}`,
              animation: 'radio-pulse 1.2s ease-in-out infinite',
            }}
          />
        )}
      </button>
    );
  }

  /* ── expanded panel ────────────────────────────────────────────── */
  return (
    <div
      style={{
        position: 'fixed',
        bottom: 16,
        right: 16,
        width: 280,
        background: '#0a0a0a',
        border: `1px solid ${playing ? station.color : '#1a1a1a'}`,
        borderRadius: 8,
        boxShadow: playing
          ? `0 0 20px ${station.color}33, 0 0 60px ${station.color}11`
          : '0 4px 24px rgba(0,0,0,.6)',
        fontFamily: '"JetBrains Mono", monospace',
        zIndex: 9999,
        overflow: 'hidden',
        transition: 'border-color .4s, box-shadow .4s',
      }}
    >
      {/* header */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '8px 12px',
          borderBottom: '1px solid #1a1a1a',
          fontSize: 11,
          color: station.color,
          letterSpacing: 1,
        }}
      >
        <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <Radio size={12} />
          MIDI RADIO
        </span>
        <button
          onClick={() => setOpen(false)}
          style={{
            background: 'none',
            border: 'none',
            color: '#555',
            cursor: 'pointer',
            padding: 2,
            display: 'flex',
          }}
        >
          <X size={12} />
        </button>
      </div>

      {/* station display */}
      <div style={{ padding: '12px 12px 8px', textAlign: 'center' }}>
        {/* visualiser bar */}
        <div
          style={{
            display: 'flex',
            justifyContent: 'center',
            gap: 2,
            height: 24,
            alignItems: 'flex-end',
            marginBottom: 8,
          }}
        >
          {Array.from({ length: 16 }).map((_, i) => (
            <div
              key={i}
              style={{
                width: 3,
                borderRadius: 1,
                background: playing ? station.color : '#222',
                opacity: playing ? 0.3 + Math.random() * 0.7 : 0.2,
                height: playing ? 4 + Math.random() * 18 : 3,
                transition: 'height .15s, background .3s',
                animation: playing ? `bar-dance ${0.3 + Math.random() * 0.5}s ease-in-out infinite alternate` : 'none',
                animationDelay: `${i * 0.05}s`,
              }}
            />
          ))}
        </div>

        <div style={{ fontSize: 20, marginBottom: 2 }}>{station.icon}</div>
        <div
          style={{
            fontSize: 13,
            fontWeight: 700,
            color: station.color,
            textShadow: playing ? `0 0 8px ${station.color}66` : 'none',
            letterSpacing: 0.5,
          }}
        >
          {station.name}
        </div>
        <div style={{ fontSize: 9, color: '#555', marginTop: 2 }}>
          {station.bpm} BPM &middot; {station.scale}
        </div>
      </div>

      {/* controls */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 8,
          padding: '4px 12px 10px',
        }}
      >
        {/* play / stop */}
        <button
          onClick={togglePlay}
          style={{
            width: 36,
            height: 36,
            borderRadius: '50%',
            border: `2px solid ${playing ? station.color : '#333'}`,
            background: playing ? `${station.color}22` : 'transparent',
            color: playing ? station.color : '#888',
            cursor: 'pointer',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontSize: 14,
            transition: 'all .2s',
          }}
          title={playing ? 'Stop' : 'Play'}
        >
          {playing ? '■' : '▶'}
        </button>

        {/* next station */}
        <button
          onClick={nextStation}
          style={{
            width: 28,
            height: 28,
            borderRadius: '50%',
            border: '1px solid #333',
            background: 'transparent',
            color: '#888',
            cursor: 'pointer',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            transition: 'all .2s',
          }}
          title="Next station"
        >
          <SkipForward size={12} />
        </button>

        {/* mute */}
        <button
          onClick={toggleMute}
          style={{
            background: 'none',
            border: 'none',
            color: muted ? '#ff3333' : '#888',
            cursor: 'pointer',
            padding: 4,
            display: 'flex',
          }}
          title={muted ? 'Unmute' : 'Mute'}
        >
          {muted ? <VolumeX size={14} /> : <Volume2 size={14} />}
        </button>

        {/* volume slider */}
        <input
          type="range"
          min={0}
          max={1}
          step={0.01}
          value={muted ? 0 : vol}
          onChange={(e) => {
            const v = parseFloat(e.target.value);
            setVol(v);
            if (muted && v > 0) setMuted(false);
          }}
          style={{
            width: 70,
            accentColor: station.color,
            cursor: 'pointer',
          }}
          title={`Volume: ${Math.round((muted ? 0 : vol) * 100)}%`}
        />
      </div>

      {/* station list */}
      <div
        style={{
          borderTop: '1px solid #1a1a1a',
          maxHeight: 130,
          overflowY: 'auto',
        }}
      >
        {STATIONS.map((s, i) => (
          <button
            key={s.name}
            onClick={() => {
              setStationIdx(i);
              radio.setStation(i);
            }}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              width: '100%',
              padding: '6px 12px',
              background: i === stationIdx ? `${s.color}11` : 'transparent',
              border: 'none',
              borderLeft: i === stationIdx ? `2px solid ${s.color}` : '2px solid transparent',
              color: i === stationIdx ? s.color : '#666',
              cursor: 'pointer',
              fontFamily: 'inherit',
              fontSize: 11,
              textAlign: 'left',
              transition: 'all .15s',
            }}
          >
            <span>{s.icon}</span>
            <span style={{ flex: 1 }}>{s.name}</span>
            <span style={{ fontSize: 9, opacity: 0.5 }}>{s.bpm}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
