// server.cjs - CommonJS Express server acting as a proxy to Murf TTS
// Run: node server.cjs

const express = require("express");
const morgan = require("morgan");
const cors = require("cors");
const dotenv = require("dotenv");
const { synthesizeSpeech } = require("./services/ttsService");

dotenv.config();

const app = express();
app.use(cors());
app.use(express.json());
app.use(morgan("dev"));

app.get("/health", (_req, res) => res.json({ ok: true }));

app.post("/proxy/murf", async (req, res) => {
  try {
    if (!process.env.MURF_API_KEY) {
      return res.status(500).json({ error: "MURF_API_KEY missing" });
    }

    const { text, voiceId } = req.body || {};
    if (!text || !text.trim()) {
      return res.status(400).json({ error: "text is required" });
    }

    const result = await synthesizeSpeech(text, voiceId || "ariana");
    return res.json(result);
  } catch (err) {
    console.error("MURF proxy error:", err);
    return res.status(502).json({ error: err.message || "TTS failed" });
  }
});

const PORT = process.env.PORT || 5050;
app.listen(PORT, () => {
  console.log(`Node proxy on http://localhost:${PORT}`);
});
