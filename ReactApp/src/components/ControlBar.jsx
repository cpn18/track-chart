/* Sets up control bar for playback
TODO: add functionality to buttons and make them mutually exclusive*/
import React, { useState } from 'react';
import './ControlBar.css';
import { useTheme } from '../ThemeContext';

/* Take in props from Home.jsx */
const Controlbar = ({ isPlaying: externalIsPlaying, setIsPlaying: externalSetIsPlaying,
  onFastForward, onRewind, seekDisabled }) => {
  const { isDarkMode } = useTheme();
  const [isCentering, setIsCentering] = useState(false);
  const [localIsPlaying, setLocalIsPlaying] = useState(true);
  const [showSpeed, setShowSpeed] = useState(false);
  const [playbackSpeed, setPlaybackSpeed] = useState(1);

  const isPlaying = externalIsPlaying !== undefined ? externalIsPlaying : localIsPlaying;
  const setIsPlaying = externalSetIsPlaying || setLocalIsPlaying;

   const toggleSpeedModal = () => {
    setShowSpeed(!showSpeed);
  };

  const handlePlayPause = async () => {
    const nextPlaying = !isPlaying;
    setIsPlaying(nextPlaying);

    const endpoint = nextPlaying ? '/playback/play' : '/playback/pause';
    try {
      await fetch(endpoint, { method: 'POST' });
    } catch (err) {
      console.error('Error toggling play/pause:', err);
    }
  };

  const handleSpeedChange = async (speed) => {
    try {
      const response = await fetch('/playback/speed', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ speed }),
      });
      if (!response.ok) {
        throw new Error(response.status + ' ' + await response.text());
      }
      setPlaybackSpeed(speed);
    } catch (err) {
      console.error('Error changing playback speed:', err);
    }
  };

  return (
    <div className="desktop-control">
      {/*UNH 2027 Capstone Work*/}
      {/*Icons from Icons8*/}


      {/* button to play/pause playback */}
      <button
        className="play-button"
        onClick={handlePlayPause}
        title={isPlaying ? 'Pause' : 'Play'}
      >
        <img
          src={
            isDarkMode
              ? isPlaying
                ? `/pauseicon_dark.png`
                : `/playicon_dark.png`
              : isPlaying
                ? `/pauseicon_light.png`
                : `/playicon_light.png`
          }
          alt={isPlaying ? 'Playing' : 'Paused'}
          className="play-icon"
        />
      </button>

      {/* Fast Forward: jump ahead 10 seconds */}
      <button
        className="fast-forward-button"
        onClick={onFastForward}
        disabled={seekDisabled}
        title="Jump forward 10 seconds"
      >
        <img
          src={
            isDarkMode
              ? `/fastforwardicon_darkDisabled.png`
              : `/fastforwardicon_lightDisabled.png`
          }
          alt="Jump forward 10 seconds"
          className="fast-forward-icon"
        />
      </button>

      {/* Rewind: jump back 10 seconds */}
      <button
        className="rewind-button"
        onClick={onRewind}
        disabled={seekDisabled}
        title="Jump backward 10 seconds"
      >
        <img
          src={
            isDarkMode
              ? `/rewindicon_darkDisabled.png`
              : `/rewindicon_lightDisabled.png`
          }
          alt="Jump backward 10 seconds"
          className="rewind-icon"
        />
      </button>

      {/* button to adjust speed of playback */}
      <button
        className="speed-button"
        onClick={toggleSpeedModal}
        title={'Adjust Playback Speed'}
      >
        <img
          src={
            isDarkMode
              ? `/speedicon_dark.png`
              : `/speedicon_light.png`
          }
          alt={'Adjust Playback Speed'}
          className="speed-icon"
        />
      </button>
      
      {/* render speed control menu */}
      {showSpeed && (
        <div className="speed-modal-overlay">
          <div className="speed-modal-content">
            <h1>Welcome to the Playback Speed Adjustment!</h1>
              <p>
                To adjust the speed of your playback, please select one of the speeds below.
              </p>
              {/* 0.5 mark - currently causes a flip into dark mode when pressed (needs to be changed to effect speed) */} 
              <div className="speed-modal-buttons">
                  <button
                    className={`half-speed-modal-button ${playbackSpeed === 0.5 ? 'selected' : ''}`}
                    onClick={() => handleSpeedChange(0.5)}
                  >
                    0.5x
                  </button>

                  <button
                    className={`reg-speed-modal-button ${playbackSpeed === 1 ? 'selected' : ''}`}
                    onClick={() => handleSpeedChange(1)}
                  >
                    1x
                  </button>

                  <button
                    className={`one-half-speed-modal-button ${playbackSpeed === 2 ? 'selected' : ''}`}
                    onClick={() => handleSpeedChange(2)}
                  >
                    2x
                  </button>

                  <button
                    className={`double-speed-modal-button ${playbackSpeed === 10 ? 'selected' : ''}`}
                    onClick={() => handleSpeedChange(10)}
                  >
                    10x
                  </button>
                </div>
              <button className="modal-button cancel" onClick={toggleSpeedModal}>
                CLOSE
              </button>
          </div>
        </div>
      )}
    </div>
  );
};

export default Controlbar;