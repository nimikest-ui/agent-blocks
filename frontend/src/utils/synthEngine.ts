/**
 * synthEngine.ts — Procedural ambient synth radio.
 *
 * Generates endless calming electro-space-retro game music
 * using the Web Audio API. No samples, no fetch — pure oscillators,
 * filters, and gain envelopes.
 *
 * Stations:
 *   0  Deep Space    — slow evolving pads, gentle arpeggios, reverb wash
 *   1  Neon Grid     — 80s synthwave arps, steady bass, warm filter
 *   2  Quantum Drift — ethereal detuned oscillators, evolving textures
 *   3  Pixel Dreams  — chiptune arps, square-wave melodies, game-music feel
 *   4  Void Signal   — dark ambient drones, sparse minimal pings
 */

/* ── Musical data ─────────────────────────────────────────────────── */

/** MIDI note → frequency */
const midiToFreq = (n: number) => 440 * 2 ** ((n - 69) / 12);

/** scales (as semitone offsets from root) */
const SCALES = {
  minor:      [0, 2, 3, 5, 7, 8, 10],
  dorian:     [0, 2, 3, 5, 7, 9, 10],
  phrygian:   [0, 1, 3, 5, 7, 8, 10],
  pentatonic: [0, 3, 5, 7, 10],
  lydian:     [0, 2, 4, 6, 7, 9, 11],
} as const;

/** chord shapes (semitone offsets) */
const CHORDS = {
  min7:   [0, 3, 7, 10],
  maj7:   [0, 4, 7, 11],
  min9:   [0, 3, 7, 10, 14],
  sus4:   [0, 5, 7],
  add9:   [0, 4, 7, 14],
  dim:    [0, 3, 6],
  power:  [0, 7, 12],
};

type ScaleName  = keyof typeof SCALES;
type ChordName  = keyof typeof CHORDS;
type WaveShape  = OscillatorType;

/* ── Station presets ──────────────────────────────────────────────── */

export interface Station {
  name: string;
  icon: string;
  bpm: number;
  root: number;          // MIDI root note
  scale: ScaleName;
  chordProg: ChordName[];
  padWave: WaveShape;
  padFilterHz: number;
  arpWave: WaveShape;
  arpOctaves: number;
  arpPattern: number[];  // scale-degree indices
  bassWave: WaveShape;
  bassOctave: number;
  percEnable: boolean;
  percFreq: number;
  reverbDecay: number;
  color: string;         // UI accent color
}

export const STATIONS: Station[] = [
  {
    name: 'Deep Space',
    icon: '🌌',
    bpm: 68,
    root: 48,           // C3
    scale: 'minor',
    chordProg: ['min7', 'sus4', 'min9', 'maj7'],
    padWave: 'sine',
    padFilterHz: 800,
    arpWave: 'triangle',
    arpOctaves: 2,
    arpPattern: [0, 2, 4, 6, 4, 2],
    bassWave: 'sine',
    bassOctave: -2,
    percEnable: false,
    percFreq: 60,
    reverbDecay: 4.0,
    color: '#00ff41',
  },
  {
    name: 'Neon Grid',
    icon: '🌃',
    bpm: 92,
    root: 50,           // D3
    scale: 'dorian',
    chordProg: ['min7', 'min7', 'maj7', 'sus4'],
    padWave: 'sawtooth',
    padFilterHz: 1200,
    arpWave: 'sawtooth',
    arpOctaves: 2,
    arpPattern: [0, 3, 5, 7, 5, 3, 0, 7],
    bassWave: 'sawtooth',
    bassOctave: -2,
    percEnable: true,
    percFreq: 55,
    reverbDecay: 2.0,
    color: '#ff00ff',
  },
  {
    name: 'Quantum Drift',
    icon: '🔮',
    bpm: 56,
    root: 45,           // A2
    scale: 'phrygian',
    chordProg: ['min9', 'dim', 'sus4', 'min7'],
    padWave: 'triangle',
    padFilterHz: 600,
    arpWave: 'sine',
    arpOctaves: 3,
    arpPattern: [0, 4, 2, 6, 1, 5],
    bassWave: 'triangle',
    bassOctave: -2,
    percEnable: false,
    percFreq: 40,
    reverbDecay: 5.0,
    color: '#00ffff',
  },
  {
    name: 'Pixel Dreams',
    icon: '👾',
    bpm: 110,
    root: 52,           // E3
    scale: 'pentatonic',
    chordProg: ['power', 'sus4', 'power', 'add9'],
    padWave: 'square',
    padFilterHz: 2000,
    arpWave: 'square',
    arpOctaves: 2,
    arpPattern: [0, 2, 4, 2, 3, 1, 4, 0],
    bassWave: 'square',
    bassOctave: -2,
    percEnable: true,
    percFreq: 80,
    reverbDecay: 1.0,
    color: '#ffb000',
  },
  {
    name: 'Void Signal',
    icon: '🕳️',
    bpm: 48,
    root: 40,           // E2
    scale: 'lydian',
    chordProg: ['maj7', 'add9', 'sus4', 'maj7'],
    padWave: 'sine',
    padFilterHz: 400,
    arpWave: 'triangle',
    arpOctaves: 3,
    arpPattern: [0, 6, 3, 5],
    bassWave: 'sine',
    bassOctave: -1,
    percEnable: false,
    percFreq: 30,
    reverbDecay: 6.0,
    color: '#8b5cf6',
  },
];

/* ── Convolution reverb (generated impulse response) ─────────────── */

function createImpulseResponse(
  ctx: AudioContext,
  duration: number,
  decay: number,
): AudioBuffer {
  const rate = ctx.sampleRate;
  const len = rate * duration;
  const buf = ctx.createBuffer(2, len, rate);
  for (let ch = 0; ch < 2; ch++) {
    const data = buf.getChannelData(ch);
    for (let i = 0; i < len; i++) {
      data[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, decay);
    }
  }
  return buf;
}

/* ── The engine ───────────────────────────────────────────────────── */

export class SynthRadio {
  private ctx: AudioContext | null = null;
  private masterGain: GainNode | null = null;
  private convolver: ConvolverNode | null = null;
  private reverbGain: GainNode | null = null;
  private dryGain: GainNode | null = null;

  private _playing = false;
  private _station = 0;
  private _volume = 0.35;

  /* scheduling */
  private nextBeatTime = 0;
  private beatIndex = 0;
  private chordIndex = 0;
  private schedulerId: number | null = null;
  private activeOscs: OscillatorNode[] = [];

  get playing()  { return this._playing; }
  get station()  { return this._station; }
  get volume()   { return this._volume; }
  get stationData(): Station { return STATIONS[this._station]; }

  /* ── lifecycle ──────────────────────────────────────────────────── */

  async start(): Promise<void> {
    if (this._playing) return;
    if (!this.ctx) {
      this.ctx = new AudioContext();
    }
    if (this.ctx.state === 'suspended') {
      await this.ctx.resume();
    }
    this._buildGraph();
    this._playing = true;
    this.beatIndex = 0;
    this.chordIndex = 0;
    this.nextBeatTime = this.ctx.currentTime + 0.05;
    this._schedule();
  }

  stop(): void {
    this._playing = false;
    if (this.schedulerId !== null) {
      cancelAnimationFrame(this.schedulerId);
      this.schedulerId = null;
    }
    // Fade out active oscillators
    for (const o of this.activeOscs) {
      try { o.stop(this.ctx!.currentTime + 0.1); } catch { /* already stopped */ }
    }
    this.activeOscs = [];
  }

  setStation(idx: number): void {
    this._station = ((idx % STATIONS.length) + STATIONS.length) % STATIONS.length;
    if (this._playing) {
      // Rebuild reverb for new station
      this._rebuildReverb();
      // Reset beat so chord progression restarts cleanly
      this.beatIndex = 0;
      this.chordIndex = 0;
    }
  }

  nextStation(): void {
    this.setStation(this._station + 1);
  }

  setVolume(v: number): void {
    this._volume = Math.max(0, Math.min(1, v));
    if (this.masterGain && this.ctx) {
      this.masterGain.gain.setTargetAtTime(this._volume, this.ctx.currentTime, 0.05);
    }
  }

  /* ── audio graph ────────────────────────────────────────────────── */

  private _buildGraph(): void {
    const ctx = this.ctx!;
    this.masterGain = ctx.createGain();
    this.masterGain.gain.value = this._volume;

    // Dry path
    this.dryGain = ctx.createGain();
    this.dryGain.gain.value = 0.7;

    // Reverb path
    this.reverbGain = ctx.createGain();
    this.reverbGain.gain.value = 0.4;
    this.convolver = ctx.createConvolver();
    this._rebuildReverb();

    this.dryGain.connect(this.masterGain);
    this.convolver.connect(this.reverbGain);
    this.reverbGain.connect(this.masterGain);
    this.masterGain.connect(ctx.destination);
  }

  private _rebuildReverb(): void {
    if (!this.ctx || !this.convolver) return;
    const s = STATIONS[this._station];
    this.convolver.buffer = createImpulseResponse(this.ctx, s.reverbDecay, 2.5);
  }

  /* ── scheduler (lookahead) ─────────────────────────────────────── */

  private _schedule = (): void => {
    if (!this._playing || !this.ctx) return;
    const s = STATIONS[this._station];
    const secPerBeat = 60 / s.bpm;
    const lookAhead = 0.15;                     // schedule 150ms ahead

    while (this.nextBeatTime < this.ctx.currentTime + lookAhead) {
      this._playBeat(this.nextBeatTime, s);
      this.beatIndex++;
      // Advance chord every 8 beats
      if (this.beatIndex % 8 === 0) {
        this.chordIndex = (this.chordIndex + 1) % s.chordProg.length;
      }
      this.nextBeatTime += secPerBeat;
    }
    this.schedulerId = requestAnimationFrame(this._schedule);
  };

  /* ── per-beat composition ──────────────────────────────────────── */

  private _playBeat(time: number, s: Station): void {
    const ctx = this.ctx!;
    const scale = SCALES[s.scale];
    const chordShape = CHORDS[s.chordProg[this.chordIndex]];
    const secPerBeat = 60 / s.bpm;

    // ── 1. Pad (every 8 beats = new chord) ─────────────────────────
    if (this.beatIndex % 8 === 0) {
      this._playPad(ctx, time, s, chordShape, secPerBeat * 8);
    }

    // ── 2. Arpeggio ────────────────────────────────────────────────
    const arpIdx = this.beatIndex % s.arpPattern.length;
    const degree = s.arpPattern[arpIdx] % scale.length;
    const octaveShift = Math.floor(s.arpPattern[arpIdx] / scale.length) % s.arpOctaves;
    const arpNote = s.root + scale[degree] + 12 * octaveShift;
    this._playArp(ctx, time, s, arpNote, secPerBeat * 0.8);

    // ── 3. Bass (every 4 beats) ────────────────────────────────────
    if (this.beatIndex % 4 === 0) {
      const bassNote = s.root + s.bassOctave * 12 + chordShape[0];
      this._playBass(ctx, time, s, bassNote, secPerBeat * 3.5);
    }

    // ── 4. Percussion ──────────────────────────────────────────────
    if (s.percEnable) {
      // Kick on 0,4  |  hat on even beats
      if (this.beatIndex % 8 === 0 || this.beatIndex % 8 === 4) {
        this._playKick(ctx, time, s.percFreq);
      }
      if (this.beatIndex % 2 === 0) {
        this._playHat(ctx, time);
      }
    }
  }

  /* ── voices ─────────────────────────────────────────────────────── */

  private _playPad(
    ctx: AudioContext, time: number, s: Station,
    chord: number[], dur: number,
  ): void {
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0, time);
    gain.gain.linearRampToValueAtTime(0.08, time + dur * 0.3);
    gain.gain.linearRampToValueAtTime(0.06, time + dur * 0.7);
    gain.gain.linearRampToValueAtTime(0, time + dur);

    const filter = ctx.createBiquadFilter();
    filter.type = 'lowpass';
    filter.frequency.setValueAtTime(s.padFilterHz, time);
    filter.Q.value = 0.7;
    // Gentle filter sweep
    filter.frequency.linearRampToValueAtTime(s.padFilterHz * 1.4, time + dur * 0.5);
    filter.frequency.linearRampToValueAtTime(s.padFilterHz * 0.8, time + dur);

    for (const offset of chord) {
      const freq = midiToFreq(s.root + offset);
      const osc = ctx.createOscillator();
      osc.type = s.padWave;
      osc.frequency.value = freq;
      // Slight detune for richness
      osc.detune.value = (Math.random() - 0.5) * 12;
      osc.connect(filter);
      osc.start(time);
      osc.stop(time + dur + 0.1);
      this.activeOscs.push(osc);
      osc.onended = () => {
        this.activeOscs = this.activeOscs.filter(o => o !== osc);
      };

      // Second detuned oscillator for width
      const osc2 = ctx.createOscillator();
      osc2.type = s.padWave;
      osc2.frequency.value = freq;
      osc2.detune.value = (Math.random() - 0.5) * 12 + 7;
      osc2.connect(filter);
      osc2.start(time);
      osc2.stop(time + dur + 0.1);
      this.activeOscs.push(osc2);
      osc2.onended = () => {
        this.activeOscs = this.activeOscs.filter(o => o !== osc2);
      };
    }

    filter.connect(gain);
    gain.connect(this.dryGain!);
    gain.connect(this.convolver!);
  }

  private _playArp(
    ctx: AudioContext, time: number, s: Station,
    note: number, dur: number,
  ): void {
    const freq = midiToFreq(note + 12);   // arp one octave above root
    const osc = ctx.createOscillator();
    osc.type = s.arpWave;
    osc.frequency.value = freq;

    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0, time);
    gain.gain.linearRampToValueAtTime(0.06, time + 0.01);
    gain.gain.exponentialRampToValueAtTime(0.001, time + dur);

    const filter = ctx.createBiquadFilter();
    filter.type = 'lowpass';
    filter.frequency.value = 3000;
    filter.Q.value = 2;
    // Envelope the filter
    filter.frequency.setValueAtTime(4000, time);
    filter.frequency.exponentialRampToValueAtTime(800, time + dur);

    osc.connect(filter);
    filter.connect(gain);
    gain.connect(this.dryGain!);
    gain.connect(this.convolver!);
    osc.start(time);
    osc.stop(time + dur + 0.05);
    this.activeOscs.push(osc);
    osc.onended = () => {
      this.activeOscs = this.activeOscs.filter(o => o !== osc);
    };
  }

  private _playBass(
    ctx: AudioContext, time: number, s: Station,
    note: number, dur: number,
  ): void {
    const freq = midiToFreq(note);
    const osc = ctx.createOscillator();
    osc.type = s.bassWave;
    osc.frequency.value = freq;

    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0, time);
    gain.gain.linearRampToValueAtTime(0.12, time + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.001, time + dur);

    const filter = ctx.createBiquadFilter();
    filter.type = 'lowpass';
    filter.frequency.value = 300;
    filter.Q.value = 1;

    osc.connect(filter);
    filter.connect(gain);
    gain.connect(this.dryGain!);
    osc.start(time);
    osc.stop(time + dur + 0.05);
    this.activeOscs.push(osc);
    osc.onended = () => {
      this.activeOscs = this.activeOscs.filter(o => o !== osc);
    };
  }

  private _playKick(ctx: AudioContext, time: number, baseFreq: number): void {
    const osc = ctx.createOscillator();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(baseFreq * 3, time);
    osc.frequency.exponentialRampToValueAtTime(baseFreq, time + 0.08);

    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.18, time);
    gain.gain.exponentialRampToValueAtTime(0.001, time + 0.3);

    osc.connect(gain);
    gain.connect(this.dryGain!);
    osc.start(time);
    osc.stop(time + 0.35);
    this.activeOscs.push(osc);
    osc.onended = () => {
      this.activeOscs = this.activeOscs.filter(o => o !== osc);
    };
  }

  private _playHat(ctx: AudioContext, time: number): void {
    // White-noise burst through highpass
    const bufferSize = ctx.sampleRate * 0.04;
    const buf = ctx.createBuffer(1, bufferSize, ctx.sampleRate);
    const data = buf.getChannelData(0);
    for (let i = 0; i < bufferSize; i++) {
      data[i] = Math.random() * 2 - 1;
    }
    const src = ctx.createBufferSource();
    src.buffer = buf;

    const hp = ctx.createBiquadFilter();
    hp.type = 'highpass';
    hp.frequency.value = 8000;

    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.04, time);
    gain.gain.exponentialRampToValueAtTime(0.001, time + 0.04);

    src.connect(hp);
    hp.connect(gain);
    gain.connect(this.dryGain!);
    src.start(time);
  }

  /** Cleanup everything */
  dispose(): void {
    this.stop();
    if (this.ctx) {
      this.ctx.close();
      this.ctx = null;
    }
  }
}

/** Singleton for the whole app */
export const radio = new SynthRadio();
