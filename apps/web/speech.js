// The microphone: the browser's speech recognition, on this device only.
//
// No real user text may go to a cloud service (CLAUDE.md), and most browsers send the audio
// to their maker's servers. So recognition runs only with `processLocally`, where the browser
// offers it (Chrome and Edge with an installed language pack). Anywhere else the mic stays
// off and the text is typed. The app uses Android's own recognizer instead.

const Speech = (() => {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const LANGS = ["en-IN", "en-US"]; // the first one this device can do is used

  function supported() {
    return !!Recognition && typeof Recognition.available === "function";
  }

  async function localLanguage() {
    if (!Recognition || typeof Recognition.available !== "function") return { state: "none" };
    for (const lang of LANGS) {
      const state = await Recognition.available({ langs: [lang], processLocally: true });
      if (state === "available") return { state, lang };
    }
    for (const lang of LANGS) {
      const state = await Recognition.available({ langs: [lang], processLocally: true });
      if (state === "downloadable" || state === "downloading") return { state, lang };
    }
    return { state: "unavailable" };
  }

  async function install(lang) {
    return Recognition.install({ langs: [lang], processLocally: true });
  }

  // Starts listening. `onText(finalText)` gets each finished phrase; `onEnd()` when it stops.
  function listen(lang, onText, onEnd, onError) {
    const recognition = new Recognition();
    recognition.lang = lang;
    recognition.processLocally = true; // never the cloud service
    recognition.continuous = true;
    recognition.interimResults = false;
    recognition.onresult = (event) => {
      for (let i = event.resultIndex; i < event.results.length; i++) {
        if (event.results[i].isFinal) onText(event.results[i][0].transcript.trim());
      }
    };
    recognition.onerror = (event) => onError(event.error);
    recognition.onend = onEnd;
    recognition.start();
    return recognition;
  }

  return { supported, localLanguage, install, listen };
})();
