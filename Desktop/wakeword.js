const path = require('path')
const { Porcupine } = require('@picovoice/porcupine-node')
const { PvRecorder } = require('@picovoice/pvrecorder-node')

async function start(onWake) {
  const porcupine = new Porcupine(process.env.PICOVOICE_KEY,
    [path.join(__dirname, 'hello-alfred.ppn')], [0.6])
  const recorder = new PvRecorder(porcupine.frameLength, -1)
  recorder.start()
  let cooling = false
  while (true) {
    const pcm = await recorder.read()
    if (!cooling && porcupine.process(pcm) >= 0) {
      onWake(); cooling = true
      setTimeout(() => (cooling = false), 5000)
    }
  }
}
module.exports = { start }