import React, { useState, useRef, useEffect } from 'react';
import Slider from 'react-input-slider';
import './Slider.css';

// HH:MM:SS (UTC) for display
const clock = (ms) => new Date(ms).toISOString().slice(11, 19);

export default function SliderInput({ startTime, endTime, currentTime, isPlaying = true, onSeek }) {
  const [offset, setOffset] = useState(0); // seconds past startTime
  const offsetRef = useRef(0);             // latest value, readable from onDragEnd
  const isDraggingRef = useRef(false);     // prevent incoming packets from jumping slider while dragging

  useEffect(() => {
    // Only auto-advance the slider when playing and not actively dragging
    if (!startTime || !currentTime || typeof currentTime !== 'string' || isDraggingRef.current) {
      return;
    }
    const startMs = Date.parse(startTime);
    const currentMs = Date.parse(currentTime);
    if (!Number.isNaN(startMs) && !Number.isNaN(currentMs)) {
      const spanSec = endTime ? Math.max(0, Math.round((Date.parse(endTime) - startMs) / 1000)) : Infinity;
      const newOffset = Math.min(spanSec, Math.max(0, Math.round((currentMs - startMs) / 1000)));
      offsetRef.current = newOffset;
      setOffset(newOffset);
    }
  }, [currentTime, startTime, endTime, isPlaying]);

  // bounds not loaded yet
  if (!startTime || !endTime) return null;

  const startMs = Date.parse(startTime);
  const spanSec = Math.max(0, Math.round((Date.parse(endTime) - startMs) / 1000));
  const toMs = (sec) => startMs + sec * 1000;

  return (
    <div className="desktop-slider">
      <div className="slider-bubble">
        <Slider
          axis="x"
          x={offset}
          xmin={0}
          xmax={spanSec}
          onChange={({ x }) => {
            isDraggingRef.current = true;
            offsetRef.current = x;
            setOffset(x);
          }}
          onDragEnd={() => {
            isDraggingRef.current = false;
            onSeek?.(new Date(toMs(offsetRef.current)).toISOString());
          }}
          styles={{
            track: { width: 500 },
            active: { backgroundColor: '#740808' },
          }}
        />
      </div>
      <div className="timestamp-label">{clock(toMs(offset))}</div>
    </div>
  );
}
