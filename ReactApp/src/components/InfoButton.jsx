import React, { useState } from 'react';
import './InfoButton.css';

/**
 * Info Button:
 * Provide users with infomation regarding using playback functionality
 */

const InfoButton = () => {
  const [showInfo, setShowInfo] = useState(false); // state - toggle text visibility
  
  const toggleInfo = () => {
    setShowInfo(!showInfo);
  };

  return (
    <div className="desktop-info">
    
      {/* question mark - toggling text */}
      <div className="toggle-info-icon" onClick={toggleInfo} title="Toggle Info">
        ?
      </div>

      {/* render info text (based on ? status) */}
      {showInfo && (
        <div className="modal-overlay">
          <div className="modal-content">
            <h1>Welcome to the PiRail Playback!</h1>
              <p>
                To upload a file, click the file upload button on the right hand side of the screen. You will be prompted to upload a JSON file.
              </p>
              <p>
                This will be loaded into the PiRail web app and displayed against the entirety of the UI <br></br>.
              </p>
              <p>
                The PLAY button will now be transferred to PAUSE.
              </p>
              <h2>To interact with the playback:</h2>
              <p>
                Play/Pause: Starts and stops the playback of your file
              </p>
              <p>
                Fast-Forward/Rewind: Move through the playback in increments of 10 seconds
              </p>
              <p>
                Speed Control: Allows you to select the speed of the playback. You can either slow it down by selecting a value less than 1 or speed it up by selecting a value greater than 1. To return to true speed, select 1
              </p>
              <p>
                Add POI: Add a point of interest to the map that will remain while you interact with the playback
              </p>
              <p>
                Position Lock/Free Scroll: When position lock is enabled, the map will follow the train. When free scroll is enabled, the map with remain wherever you set it
              </p>
              <p></p>
              <p>
              <br></br>
              </p>
              <button className="modal-button cancel" onClick={toggleInfo}>
                CANCEL
              </button>
          </div>
        </div>
      )}

    </div>
  );
};

export default InfoButton;
