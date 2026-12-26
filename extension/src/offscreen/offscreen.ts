let activeRecorder: MediaRecorder | null = null;
let stopTimer: number | null = null;

async function recordTabAudio(
  streamId: string,
  durationMs: number
): Promise<{ ok: boolean; audioBase64?: string; mimeType?: string; error?: string }> {
  try {
    const constraints = {
      audio: {
        mandatory: {
          chromeMediaSource: "tab",
          chromeMediaSourceId: streamId,
        },
      },
      video: false,
    } as unknown as MediaStreamConstraints;

    const stream = await navigator.mediaDevices.getUserMedia(constraints);

    // Keep audio audible to the user while recording
    const audioCtx = new AudioContext();
    const source = audioCtx.createMediaStreamSource(stream);
    source.connect(audioCtx.destination);

    const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
      ? "audio/webm;codecs=opus"
      : "audio/webm";
    const chunks: BlobPart[] = [];
    const recorder = new MediaRecorder(stream, { mimeType });
    activeRecorder = recorder;

    return await new Promise((resolve) => {
      recorder.ondataavailable = (evt) => {
        if (evt.data && evt.data.size > 0) {
          chunks.push(evt.data);
        }
      };

      recorder.onerror = () => {
        cleanup();
        resolve({ ok: false, error: "Lỗi MediaRecorder khi thu âm tab." });
      };

      recorder.onstop = async () => {
        cleanup();
        try {
          const blob = new Blob(chunks, { type: mimeType });
          const buffer = await blob.arrayBuffer();
          const bytes = new Uint8Array(buffer);
          let binary = "";
          const chunkSize = 0x8000;
          for (let i = 0; i < bytes.length; i += chunkSize) {
            binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
          }
          resolve({
            ok: true,
            audioBase64: btoa(binary),
            mimeType,
          });
        } catch (err) {
          resolve({ ok: false, error: String(err) });
        }
      };

      const cleanup = () => {
        if (stopTimer !== null) {
          clearTimeout(stopTimer);
          stopTimer = null;
        }
        activeRecorder = null;
        stream.getTracks().forEach((t) => t.stop());
        audioCtx.close().catch(() => {});
      };

      recorder.start(500);
      stopTimer = window.setTimeout(() => {
        if (recorder.state === "recording") {
          recorder.stop();
        }
      }, Math.min(Math.max(durationMs, 3000), 30000));
    });
  } catch (err) {
    return { ok: false, error: String(err) };
  }
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg?.target !== "offscreen") return false;
  if (msg.type === "START_TAB_AUDIO") {
    recordTabAudio(msg.streamId, msg.durationMs || 15000).then(sendResponse);
    return true;
  }
  if (msg.type === "STOP_TAB_AUDIO") {
    if (activeRecorder && activeRecorder.state === "recording") {
      activeRecorder.stop();
    }
    sendResponse({ ok: true });
    return false;
  }
  return false;
});
