'use client'
import { useEffect } from 'react'

export default function Home() {
  useEffect(() => { import('../lib/alfred').then(m => m.init()) }, [])
  return (
    <>
      <main className="intro">
        <h1>Alfred</h1>
        <p>A friendly assistant. Tap the bubble to wake him.</p>
      </main>

      <div className="app" id="alfred" data-open="false">
        <button className="launcher" id="launcher" aria-label="Wake Alfred">
          <span className="launcher-face"><span className="eye l"></span><span className="eye r"></span></span>
        </button>

        <section className="panel" role="dialog" aria-label="Alfred">
          <button className="close" id="close" aria-label="Close Alfred">&times;</button>
          <div className="stage">
            <button className="card" id="card" data-state="sleep" aria-label="Wake Alfred">
              <div className="eyes"><span className="eye l"></span><span className="eye r"></span></div>
              <span className="acc" id="acc" aria-hidden="true"></span>
            </button>
          </div>
          <p id="status"></p>
          <p id="caption"></p>
          <div className="row">
            <input id="msg" placeholder="Type to Alfred" autoComplete="off" />
            <button id="send">Send</button>
          </div>
        </section>
      </div>
    </>
  )
}
