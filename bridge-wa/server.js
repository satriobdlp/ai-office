const { default: makeWASocket, useMultiFileAuthState, DisconnectReason, Browsers, fetchLatestWaWebVersion } = require('@whiskeysockets/baileys');
const express = require('express');
const cors = require('cors');
const qrcode = require('qrcode');
const pino = require('pino');
const path = require('path');
const fs = require('fs');

const app = express();
app.use(cors());
app.use(express.json());

const PORT = parseInt(process.env.WA_BRIDGE_PORT || '3001', 10);
const WEBHOOK_URL = process.env.AI_OFFICE_WEBHOOK || 'http://127.0.0.1:8899/api/whatsapp/incoming';
const AUTH_DIR = process.env.WA_AUTH_DIR || path.join(__dirname, 'auth_info');

let currentQR = null;
let connectionStatus = 'disconnected'; // 'disconnected', 'connecting', 'qr_ready', 'connected', 'logged_out'
let socket = null;
let reconnectTimer = null;
let lastError = null;

async function connectToWhatsApp() {
    if (reconnectTimer) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
    }

    if (socket) {
        try {
            socket.ev.removeAllListeners();
            socket.end();
        } catch (_) {}
        socket = null;
    }

    try {
        if (!fs.existsSync(AUTH_DIR)) {
            fs.mkdirSync(AUTH_DIR, { recursive: true });
        }

        connectionStatus = 'connecting';
        lastError = null;
        const { state, saveCreds } = await useMultiFileAuthState(AUTH_DIR);

        let version;
        try {
            const waVer = await fetchLatestWaWebVersion();
            if (waVer && Array.isArray(waVer.version)) {
                version = waVer.version;
                console.log(`[WhatsApp Bridge] Using WA Web version: ${version.join('.')} (latest=${waVer.isLatest})`);
            }
        } catch (verErr) {
            console.warn('[WhatsApp Bridge] Failed to fetch WA Web version, falling back to default:', verErr.message);
        }

        const sock = makeWASocket({
            ...(version ? { version } : {}),
            auth: state,
            printQRInTerminal: false,
            logger: pino({ level: 'silent' }),
            browser: Browsers.ubuntu('Chrome'),
            connectTimeoutMs: 60000,
            defaultQueryTimeoutMs: 60000
        });

        socket = sock;

        sock.ev.on('creds.update', saveCreds);

        sock.ev.on('connection.update', async (update) => {
            const { connection, lastDisconnect, qr } = update;

            if (qr) {
                console.log('[WhatsApp Bridge] New QR code generated. Waiting to be scanned...');
                try {
                    currentQR = await qrcode.toDataURL(qr);
                    connectionStatus = 'qr_ready';
                } catch (qrErr) {
                    console.error('[WhatsApp Bridge] Failed to render QR code:', qrErr);
                }
            }

            if (connection === 'close') {
                const statusCode = lastDisconnect?.error?.output?.statusCode;
                const errMsg = lastDisconnect?.error?.message || '';
                lastError = errMsg ? `${errMsg}${statusCode ? ` (code ${statusCode})` : ''}` : (statusCode ? `code ${statusCode}` : null);
                const shouldReconnect = statusCode !== DisconnectReason.loggedOut;
                console.log(`[WhatsApp Bridge] Connection closed (code: ${statusCode}, err: ${errMsg}). Reconnect? ${shouldReconnect}`);

                socket = null;
                currentQR = null;

                if (shouldReconnect) {
                    connectionStatus = 'connecting';
                    reconnectTimer = setTimeout(() => {
                        connectToWhatsApp();
                    }, 4000);
                } else {
                    connectionStatus = 'logged_out';
                    try {
                        if (fs.existsSync(AUTH_DIR)) {
                            fs.rmSync(AUTH_DIR, { recursive: true, force: true });
                        }
                    } catch (cleanErr) {
                        console.warn('[WhatsApp Bridge] Could not clean auth folder after logout:', cleanErr.message);
                    }
                }
            } else if (connection === 'open') {
                console.log('[WhatsApp Bridge] Connected to WhatsApp!');
                connectionStatus = 'connected';
                currentQR = null;
                lastError = null;
            }
        });

        sock.ev.on('messages.upsert', async (m) => {
            if (!m.messages || m.messages.length === 0) return;
            const msg = m.messages[0];
            if (!msg.message || msg.key.fromMe) return;

            const remoteJid = msg.key.remoteJid;
            if (!remoteJid || remoteJid === 'status@broadcast' || remoteJid.endsWith('@newsletter')) return;

            const text = msg.message.conversation ||
                         msg.message.extendedTextMessage?.text ||
                         msg.message.imageMessage?.caption ||
                         msg.message.documentMessage?.caption ||
                         '';

            const trimmed = (text || '').trim();
            if (!trimmed) return;

            const pushName = msg.pushName || 'Client';
            console.log(`[WhatsApp Bridge] Received from ${remoteJid} (${pushName}): ${trimmed}`);

            try {
                const res = await fetch(WEBHOOK_URL, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        remoteJid,
                        text: trimmed,
                        pushName,
                        timestamp: msg.messageTimestamp
                    })
                });

                if (!res.ok) {
                    console.error(`[WhatsApp Bridge] AI Office Webhook response: ${res.status}`);
                }
            } catch (err) {
                console.error('[WhatsApp Bridge] Failed to deliver to AI Office Webhook:', err.message);
            }
        });

    } catch (err) {
        console.error('[WhatsApp Bridge] Error initializing connection:', err);
        connectionStatus = 'disconnected';
    }
}

// REST APIs
app.get('/api/wa/status', (req, res) => {
    res.json({
        status: connectionStatus,
        qr: currentQR,
        user: socket?.user || null,
        lastError
    });
});

app.post('/api/wa/send', async (req, res) => {
    const { jid, text } = req.body;
    if (!socket || connectionStatus !== 'connected') {
        return res.status(400).json({ error: 'WhatsApp is not connected' });
    }
    if (!jid || !text) {
        return res.status(400).json({ error: 'Missing jid or text' });
    }

    try {
        await socket.sendMessage(jid, { text });
        console.log(`[WhatsApp Bridge] Sent message to ${jid}`);
        res.json({ success: true });
    } catch (err) {
        console.error(`[WhatsApp Bridge] Send error to ${jid}:`, err);
        res.status(500).json({ error: err.message });
    }
});

app.post('/api/wa/presence', async (req, res) => {
    const { jid, state } = req.body;
    if (!socket || connectionStatus !== 'connected') {
        return res.status(400).json({ error: 'WhatsApp is not connected' });
    }
    if (!jid || !state) {
        return res.status(400).json({ error: 'Missing jid or state' });
    }

    try {
        await socket.sendPresenceUpdate(state, jid);
        res.json({ success: true });
    } catch (err) {
        res.status(500).json({ error: err.message });
    }
});

app.post('/api/wa/reconnect', (req, res) => {
    console.log('[WhatsApp Bridge] Manual reconnect requested');
    connectionStatus = 'connecting';
    connectToWhatsApp();
    res.json({ success: true, message: 'Reconnecting to WhatsApp...' });
});

app.post('/api/wa/stop', (req, res) => {
    console.log('[WhatsApp Bridge] Stop/pause requested');
    if (reconnectTimer) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
    }
    if (socket) {
        try {
            socket.ev.removeAllListeners();
            socket.end();
        } catch (_) {}
        socket = null;
    }
    currentQR = null;
    lastError = null;
    connectionStatus = 'disconnected';
    res.json({ success: true, message: 'WhatsApp Bridge stopped' });
});

app.post('/api/wa/logout', async (req, res) => {
    console.log('[WhatsApp Bridge] Logout requested');
    if (reconnectTimer) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
    }

    const oldSocket = socket;
    socket = null;
    currentQR = null;
    lastError = null;
    connectionStatus = 'connecting';

    try {
        if (oldSocket) {
            oldSocket.ev.removeAllListeners();
            await oldSocket.logout().catch(() => {});
            try { oldSocket.end(); } catch (_) {}
        }
    } catch (err) {
        console.warn('[WhatsApp Bridge] Error during socket logout:', err.message);
    }

    try {
        if (fs.existsSync(AUTH_DIR)) {
            fs.rmSync(AUTH_DIR, { recursive: true, force: true });
        }
    } catch (cleanErr) {
        console.warn('[WhatsApp Bridge] Could not clean auth folder:', cleanErr.message);
    }

    res.json({ success: true, message: 'Logged out successfully. Generating new QR...' });
    setTimeout(() => {
        connectToWhatsApp();
    }, 300);
});

process.on('uncaughtException', (err) => {
    console.error('[WhatsApp Bridge] Uncaught exception:', err);
    lastError = `Uncaught: ${err.message}`;
});

process.on('unhandledRejection', (reason) => {
    console.error('[WhatsApp Bridge] Unhandled rejection:', reason);
});

app.get('/health', (req, res) => {
    res.json({ ok: true, status: connectionStatus, uptime: process.uptime() });
});

app.listen(PORT, () => {
    console.log(`[WhatsApp Bridge] Server running on http://127.0.0.1:${PORT}`);
    console.log(`[WhatsApp Bridge] Webhook configured: ${WEBHOOK_URL}`);
    connectToWhatsApp();
});
