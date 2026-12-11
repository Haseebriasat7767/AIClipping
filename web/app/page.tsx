"use client";

import { useEffect, useState } from "react";

type JobState = {
  job_id: string;
  status: string;
  progress?: number;
  stage?: string;
  error?: string;
  result?: {
    clips: Array<{ clip_id: number; filename: string; thumbnail: string; start: number; end: number; duration: number; score: number; reason: string }>;
    notes: string[];
    transcription: { language: string; segment_count: number; language_probability: number };
  };
};

const DEFAULT_WORKER = "http://127.0.0.1:8765";

export default function Home() {
  const [worker, setWorker] = useState(DEFAULT_WORKER);
  const [connected, setConnected] = useState<boolean | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [job, setJob] = useState<JobState | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  async function checkWorker() {
    try {
      const response = await fetch(`${worker}/health`);
      if (!response.ok) throw new Error("Worker unavailable");
      const health = await response.json();
      const checks = health.checks || {
        ffmpeg: health.ffmpeg_available,
        ffprobe: health.ffprobe_available,
        subtitle_filter: health.subtitle_filter_available,
        faster_whisper: health.faster_whisper_available,
      };
      const missing = Object.entries(checks).filter(([, available]) => !available).map(([name]) => name);
      setConnected(Boolean(health.ready));
      if (missing.length) {
        const labels: Record<string, string> = {
          ffmpeg: "FFmpeg", ffprobe: "FFprobe", subtitle_filter: "FFmpeg subtitles/libass",
          faster_whisper: "Faster-Whisper",
        };
        setMessage("Worker found, but setup is incomplete: " + missing.map(name => labels[name] || name).join(", ") +
          ". Install the missing component(s), then test the connection again.");
      } else {
        setMessage("Local engine ready · FFmpeg, Urdu transcription and subtitle rendering available. Model: " +
          (health.whisper_model_size || "small") + " · Device: " + (health.whisper_device || "cpu") +
          ". The first run may download the model locally.");
      }
    } catch {
      setConnected(false);
      setMessage("Could not reach the local worker. Start it on this computer and allow the browser connection.");
    }
  }

  useEffect(() => { void checkWorker(); // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!job?.job_id || !["queued", "processing"].includes(job.status)) return;
    const timer = window.setInterval(async () => {
      try {
        const response = await fetch(`${worker}/jobs/${job.job_id}`);
        const state = await response.json();
        setJob(state);
        if (["completed", "failed"].includes(state.status)) window.clearInterval(timer);
      } catch { setMessage("Lost connection to the local worker."); }
    }, 2500);
    return () => window.clearInterval(timer);
  }, [job?.job_id, job?.status, worker]);

  async function createClips() {
    if (!file) { setMessage("Choose a video file first."); return; }
    setBusy(true); setMessage("Uploading video to your own computer's local worker…"); setJob(null);
    try {
      const body = new FormData(); body.append("file", file);
      const uploaded = await fetch(`${worker}/jobs/upload`, { method: "POST", body });
      const uploadData = await uploaded.json();
      if (!uploaded.ok) throw new Error(uploadData.detail || "Upload failed");
      const started = await fetch(`${worker}/jobs/${uploadData.job_id}/process`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ max_clips: 5, min_seconds: 15, max_seconds: 75 }),
      });
      const startData = await started.json();
      if (!started.ok) throw new Error(startData.detail || "Could not start processing");
      setJob({ job_id: uploadData.job_id, status: "queued", progress: 1 });
      setMessage("Video accepted. Analysis and Urdu transcription are running locally.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Something went wrong.");
    } finally { setBusy(false); }
  }

  const fileUrl = (name: string) => job ? `${worker}/jobs/${job.job_id}/files/${encodeURIComponent(name)}` : "#";

  return (
    <main className="shell">
      <nav className="nav"><a className="brand" href="#"><span className="brand-mark">A</span> AI<span>CLIPPING</span></a><div className="nav-right"><span className={connected ? "dot online" : "dot"} />{connected ? "LOCAL ENGINE ONLINE" : "ENGINE NOT CONNECTED"}</div></nav>
      <section className="hero">
        <div className="eyebrow"><span /> YOUR LOCAL-FIRST CLIPPING STUDIO</div>
        <h1>Long videos.<br /><em>Unmissable</em> moments.</h1>
        <p className="lead">Find the scenes worth sharing. Create vertical clips with timed Urdu subtitles — processed on your own machine.</p>
      </section>
      <section className="workspace">
        <div className="section-head"><div><div className="kicker">01 / SOURCE</div><h2>Bring your video</h2></div><span className="tag">MP4 · MOV · MKV · WEBM</span></div>
        <div className="worker-config"><label htmlFor="worker">LOCAL WORKER ADDRESS</label><div className="worker-row"><input id="worker" value={worker} onChange={e => setWorker(e.target.value.replace(/\/$/, ""))} /><button className="quiet" onClick={checkWorker}>Test connection</button></div></div>
        <label className="dropzone">
          <input type="file" accept="video/mp4,video/quicktime,video/x-matroska,video/webm" onChange={e => setFile(e.target.files?.[0] || null)} />
          <span className="upload-icon">↑</span><strong>{file ? file.name : "Drop your video here"}</strong><span>{file ? `${(file.size / 1024 / 1024).toFixed(1)} MB · Ready to process` : "or click to browse files · Up to 2 GB by default"}</span>
        </label>
        <div className="action-row"><p>Only upload content you own or have permission to edit.</p><button className="primary" disabled={!file || busy} onClick={createClips}>{busy ? "Working…" : "Find my best clips"} <span>↗</span></button></div>
        {message && <p className="message">{message}</p>}
      </section>
      {job && <section className="results">
        <div className="section-head"><div><div className="kicker">02 / PROCESSING</div><h2>Your clip session</h2></div><span className="tag">{job.status.toUpperCase()}</span></div>
        {["queued", "processing"].includes(job.status) && <div className="progress-wrap"><div className="progress-label"><span>{job.stage || "Preparing local engine"}</span><span>{job.progress || 0}%</span></div><div className="track"><div style={{ width: `${job.progress || 3}%` }} /></div><p className="muted">First run may take longer while the local Urdu speech model downloads.</p></div>}
        {job.status === "failed" && <p className="error">{job.error || "Processing failed. Check the local worker terminal for details."}</p>}
        {job.status === "completed" && job.result && <>
          <div className="stats"><div><b>{job.result.clips.length}</b><span>CLIPS CREATED</span></div><div><b>{job.result.transcription.segment_count}</b><span>URDU SPEECH SEGMENTS</span></div><div><b>{job.result.transcription.language.toUpperCase()}</b><span>DETECTED LANGUAGE</span></div></div>
          <div className="clip-grid">{job.result.clips.map(clip => <article className="clip" key={clip.clip_id}><a href={fileUrl(clip.filename)} target="_blank" rel="noreferrer"><div className="clip-thumb"><img src={fileUrl(clip.thumbnail)} alt={`Clip ${clip.clip_id} thumbnail`} /><span>↗ PREVIEW</span></div></a><div className="clip-info"><div><b>CLIP {String(clip.clip_id).padStart(2, "0")}</b><span>{Math.round(clip.duration)} SEC</span></div><p>{clip.reason}</p><p className="clip-meta">SOURCE {Math.floor(clip.start / 60)}:{String(Math.floor(clip.start % 60)).padStart(2, "0")} – {Math.floor(clip.end / 60)}:{String(Math.floor(clip.end % 60)).padStart(2, "0")} · SCORE {clip.score.toFixed(1)}</p><video className="clip-player" controls preload="metadata" playsInline src={fileUrl(clip.filename)} /><a className="download" href={fileUrl(clip.filename)} download>Download MP4 ↓</a></div></article>)}</div>
          {job.result.notes.map(note => <p className="muted note" key={note}>• {note}</p>)}
        </>}
      </section>}
      <footer><span>AIClipping / PRIVATE BY DESIGN</span><span>NO EXTERNAL AI API · LOCAL PROCESSING</span></footer>
    </main>
  );
}
