document.addEventListener("DOMContentLoaded", () => {
  const modal = document.getElementById("projectModal");
  const modalBody = document.getElementById("modal-body");
  const closeBtn = modal.querySelector(".close-btn");
  const modalContent = modal.querySelector(".modal-content");
  let lastFocus = null;

  const projects = {
    "Plane": `
      <h2 id="modal-title">RC F-35B with vertical takeoff</h2>
      <p>A 1:13 scale F-35B Lightning II with VTOL, built with my partner Eric.</p>
      <ul>
        <li>3D modelling the frame</li>
        <li>Airfoil analysis</li>
        <li>Custom-built flight controller</li>
        <li>Material selection</li>
        <li>Building the plane</li>
        <li>Test flights</li>
        <li>Maiden flight</li>
      </ul>
      <h3>Tools used</h3>
      <p>VS Code, C, GitHub, Airfoil Tools, XFLR5, Fusion 360</p>
    `,
    "Drone": `
      <h2 id="modal-title">Custom-built drone</h2>
      <p>A custom-framed 6-DOF drone with a custom flight controller, built with my partner Eric.</p>
      <ul>
        <li>3D modelling the frame</li>
        <li>Aerodynamic analysis</li>
        <li>Custom-built flight controller</li>
        <li>Material selection</li>
        <li>Building the drone</li>
        <li>Test flights</li>
        <li>Maiden flight</li>
      </ul>
      <h3>Tools used</h3>
      <p>VS Code, C, GitHub, MATLAB, Onshape</p>
    `,
    "Live-CFD": `
      <h2 id="modal-title">A live CFD tool</h2>
      <p>A tool my partner and I are building to analyze aerodynamics in real time.</p>
      <ul>
        <li>Aerodynamic analysis</li>
        <li>Fluid dynamics analysis</li>
        <li>Custom physics engine</li>
        <li>Frame-by-frame analysis</li>
        <li>AI live model helper</li>
        <li>3D live view</li>
      </ul>
      <h3>Tools used</h3>
      <p>VS Code, C, GitHub</p>
    `,
    "Keep-Talking": `
      <h2 id="modal-title">Keep Talking and Nobody Explodes, for real</h2>
      <p>A physical replica of the game Keep Talking and Nobody Explodes, built with my partner Eric.</p>
      <ul>
        <li>Arduino-to-Python communication</li>
        <li>Custom Arduino firmware</li>
        <li>Custom SPI OLED firmware</li>
        <li>3D modelling</li>
        <li>PCB design</li>
      </ul>
      <h3>Tools used</h3>
      <p>VS Code, Python, Arduino IDE, GitHub</p>
    `,
    "Project Kestrel": `
      <h2 id="modal-title">Project Kestrel</h2>
      <p>A flight computer built from scratch on an STM32, a foam EDF jet, and a neural network trained to fly it. No Pixhawk, no off-the-shelf autopilot. Every step becomes a video.</p>
      <ul>
        <li>Season 1: flight computer, sensors and failsafe</li>
        <li>Season 2: wind tunnel and 6-DOF flight simulator</li>
        <li>Season 3: trainer plane and flight test data</li>
        <li>Season 4: the EDF jet</li>
        <li>Season 5: the AI autopilot, from imitation learning to reinforcement learning</li>
      </ul>
      <h3>Tools used</h3>
      <p>STM32 (Nucleo-G474RE), Jetson Nano, oscilloscope, C/C++, Python, JSBSim</p>
    `
  };

  function openModal(key) {
    const content = projects[key];
    modalBody.innerHTML = content || `
      <h2 id="modal-title">Project unavailable</h2>
      <p>No details were found for this project.</p>
    `;
    lastFocus = document.activeElement;
    modal.hidden = false;
    document.body.classList.add("modal-open");
    modalContent.focus();
  }

  function closeModal() {
    modal.hidden = true;
    document.body.classList.remove("modal-open");
    if (lastFocus) lastFocus.focus();
  }

  document.querySelectorAll("[data-project]").forEach(el => {
    el.addEventListener("click", () => openModal(el.dataset.project));
  });

  closeBtn.addEventListener("click", closeModal);

  modal.addEventListener("click", e => {
    if (e.target === modal) closeModal();
  });

  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && !modal.hidden) closeModal();
  });

  // Paste your YouTube channel or playlist link here when the first video is up,
  // e.g. "https://www.youtube.com/@your-channel". Leave it empty until then.
  const YOUTUBE_URL = "";

  const watchBtn = document.getElementById("watch-btn");
  const watchNote = document.getElementById("watch-note");
  if (watchBtn) {
    if (YOUTUBE_URL.startsWith("https://")) {
      watchBtn.href = YOUTUBE_URL;
      watchBtn.target = "_blank";
      watchBtn.rel = "noopener";
    } else {
      watchBtn.addEventListener("click", e => {
        e.preventDefault();
        watchNote.textContent = "Videos coming soon. The first episode is in the works.";
      });
    }
  }

  const year = document.getElementById("year");
  if (year) year.textContent = new Date().getFullYear();
});
