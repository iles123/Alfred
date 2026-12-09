const fs = require('fs')
fs.rmSync('app', { recursive: true, force: true })
fs.cpSync('../frontend/web/out', 'app', { recursive: true })
