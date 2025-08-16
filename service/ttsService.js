// services/ttsService.js - isolates all Murf API logic

const fetch = require("node-fetch");

async function synthesizeSpeech(text, voiceId = "ariana") {
  const r = await fetch("https://api.murf.ai/v1/speech/synthesize", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${process.env.MURF_API_KEY}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      text,
      voiceId,
      format: "MP3",
      sampleRate: 24000,
    }),
  });

  if (!r.ok) {
    // bubble up the raw Murf error for easier debugging
    const errText = await r.text();
    throw new Error(errText);
  }

  // Murf returns JSON with an audio URL and metadata
  return r.json();
}

module.exports = { synthesizeSpeech };
