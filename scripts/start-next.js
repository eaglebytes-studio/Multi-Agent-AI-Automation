'use strict';

const net = require('node:net');
const path = require('node:path');
const { spawn } = require('node:child_process');

const root = path.resolve(__dirname, '..');
const publicPort = Number(process.env.PORT) || 3000;
const backendPort = Number(process.env.BACKEND_PORT) || 3001;
const nextCommand = process.argv[2] === 'dev' ? 'dev' : 'start';
const nextBin = path.join(root, 'node_modules', 'next', 'dist', 'bin', 'next');
const nextHost = nextCommand === 'dev' ? '127.0.0.1' : '0.0.0.0';
let stopping = false;
let nextProcess;
let backendProcess;

const localEnvironment = { ...process.env };
delete localEnvironment.VERCEL;
delete localEnvironment.VERCEL_ENV;
delete localEnvironment.VERCEL_URL;

function stop(code) {
  if (stopping) return;
  stopping = true;
  if (nextProcess && nextProcess.exitCode === null) nextProcess.kill('SIGTERM');
  if (backendProcess && backendProcess.exitCode === null) backendProcess.kill('SIGTERM');
  process.exitCode = code;
}

function waitForBackend() {
  return new Promise((resolve, reject) => {
    const deadline = Date.now() + 30000;
    const attempt = () => {
      if (stopping || (backendProcess && backendProcess.exitCode !== null)) {
        reject(new Error('The Node API stopped before it became ready'));
        return;
      }
      const socket = net.createConnection({ host: '127.0.0.1', port: backendPort });
      socket.once('connect', () => {
        socket.destroy();
        resolve();
      });
      socket.once('error', () => {
        socket.destroy();
        if (Date.now() >= deadline) {
          reject(new Error(`The Node API did not listen on port ${backendPort} within 30 seconds`));
        } else {
          setTimeout(attempt, 250);
        }
      });
    };
    attempt();
  });
}

process.on('SIGINT', () => stop(0));
process.on('SIGTERM', () => stop(0));

backendProcess = spawn(process.execPath, [path.join(root, 'server.js')], {
  cwd: root,
  env: { ...localEnvironment, PORT: String(backendPort), BIND_HOST: '127.0.0.1' },
  stdio: 'inherit'
});
backendProcess.on('error', (error) => {
  console.error('Could not start the Node API:', error);
  stop(1);
});
backendProcess.on('exit', (code) => {
  if (!stopping) {
    console.error(`The Node API exited unexpectedly with code ${code}`);
    stop(code || 1);
  }
});

waitForBackend().then(() => {
  if (stopping) return;
  nextProcess = spawn(process.execPath, [
    nextBin,
    nextCommand,
    '--port',
    String(publicPort),
    '--hostname',
    nextHost
  ], {
    cwd: root,
    env: { ...localEnvironment, BACKEND_PORT: String(backendPort) },
    stdio: 'inherit'
  });
  nextProcess.on('error', (error) => {
    console.error('Could not start Next.js:', error);
    stop(1);
  });
  nextProcess.on('exit', (code) => stop(code || 0));
}).catch((error) => {
  console.error(error.message);
  stop(1);
});
