/**
 * Visual Feedback Overlay System
 * Click anywhere to leave feedback annotations
 * Press 'F' to toggle feedback mode
 * Press 'E' to export all feedback
 * Press 'C' to clear all feedback
 */

(function() {
  'use strict';
  
  const STORAGE_KEY = 'docket-feedback-annotations';
  let feedbackMode = false;
  let annotations = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
  let nextId = annotations.length ? Math.max(...annotations.map(a => a.id)) + 1 : 1;

  // Create overlay UI
  const overlay = document.createElement('div');
  overlay.id = 'feedback-overlay';
  overlay.style.cssText = `
    position: fixed;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 999999;
  `;
  document.body.appendChild(overlay);

  // Create toggle button
  const toggleBtn = document.createElement('button');
  toggleBtn.id = 'feedback-toggle';
  toggleBtn.innerHTML = `
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
    </svg>
    <span>Feedback Mode</span>
  `;
  toggleBtn.style.cssText = `
    position: fixed;
    bottom: 24px;
    right: 24px;
    z-index: 1000000;
    background: linear-gradient(135deg, #1a3a3a 0%, #264f4f 100%);
    color: white;
    border: none;
    border-radius: 12px;
    padding: 12px 20px;
    font: 600 14px var(--font, sans-serif);
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 8px;
    box-shadow: 0 4px 12px rgba(26, 58, 58, 0.3), 0 2px 4px rgba(0, 0, 0, 0.1);
    transition: all 200ms cubic-bezier(0.23, 1, 0.32, 1);
    pointer-events: auto;
    user-select: none;
  `;
  toggleBtn.onmouseover = () => {
    toggleBtn.style.transform = 'translateY(-2px)';
    toggleBtn.style.boxShadow = '0 6px 16px rgba(26, 58, 58, 0.4), 0 2px 4px rgba(0, 0, 0, 0.1)';
  };
  toggleBtn.onmouseout = () => {
    toggleBtn.style.transform = 'translateY(0)';
    toggleBtn.style.boxShadow = '0 4px 12px rgba(26, 58, 58, 0.3), 0 2px 4px rgba(0, 0, 0, 0.1)';
  };
  document.body.appendChild(toggleBtn);

  // Create control panel
  const controlPanel = document.createElement('div');
  controlPanel.id = 'feedback-controls';
  controlPanel.style.cssText = `
    position: fixed;
    top: 24px;
    right: 24px;
    z-index: 1000001;
    background: rgba(244, 239, 226, 0.98);
    border: 2px solid #1a3a3a;
    border-radius: 12px;
    padding: 16px;
    box-shadow: 0 8px 24px rgba(10, 10, 10, 0.2);
    display: none;
    flex-direction: column;
    gap: 12px;
    min-width: 240px;
    pointer-events: auto;
    backdrop-filter: blur(8px);
  `;
  controlPanel.innerHTML = `
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
      <h3 style="margin: 0; font-size: 16px; font-weight: 650; color: #1a3a3a;">Feedback Mode Active</h3>
      <span style="font-size: 12px; color: #6a6a6a;">${annotations.length} notes</span>
    </div>
    <p style="margin: 0; font-size: 13px; color: #3a3a3a; line-height: 1.5;">
      Click anywhere to place a feedback marker. Type your comment and press Enter to save.
    </p>
    <div style="display: flex; gap: 8px; margin-top: 8px;">
      <button id="export-feedback" style="flex: 1; background: #1a3a3a; color: white; border: none; border-radius: 6px; padding: 8px 12px; font-size: 13px; font-weight: 600; cursor: pointer;">
        Export All
      </button>
      <button id="clear-feedback" style="flex: 1; background: white; color: #c0392b; border: 1px solid #c0392b; border-radius: 6px; padding: 8px 12px; font-size: 13px; font-weight: 600; cursor: pointer;">
        Clear All
      </button>
    </div>
    <div style="font-size: 11px; color: #6a6a6a; margin-top: 4px; padding-top: 12px; border-top: 1px solid #e0dace;">
      <strong>Shortcuts:</strong> F = toggle • E = export • C = clear • ESC = cancel
    </div>
  `;
  document.body.appendChild(controlPanel);

  // Create annotation marker
  function createMarker(x, y, id) {
    const marker = document.createElement('div');
    marker.className = 'feedback-marker';
    marker.dataset.id = id;
    marker.style.cssText = `
      position: absolute;
      left: ${x}px;
      top: ${y}px;
      width: 32px;
      height: 32px;
      background: linear-gradient(135deg, #c0392b 0%, #e05a4a 100%);
      border: 3px solid white;
      border-radius: 50%;
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;
      font-weight: 700;
      font-size: 14px;
      cursor: pointer;
      pointer-events: auto;
      box-shadow: 0 2px 8px rgba(192, 57, 43, 0.4), 0 4px 16px rgba(0, 0, 0, 0.15);
      animation: markerPop 300ms cubic-bezier(0.23, 1, 0.32, 1);
      z-index: 999999;
    `;
    marker.textContent = annotations.filter(a => a.id <= id).length;
    
    marker.onclick = (e) => {
      e.stopPropagation();
      const annotation = annotations.find(a => a.id === parseInt(id));
      if (annotation) {
        showAnnotationDialog(annotation, marker);
      }
    };
    
    return marker;
  }

  // Create input dialog
  function createInputDialog(x, y) {
    const dialog = document.createElement('div');
    dialog.className = 'feedback-input-dialog';
    dialog.style.cssText = `
      position: absolute;
      left: ${x + 40}px;
      top: ${y}px;
      background: white;
      border: 2px solid #1a3a3a;
      border-radius: 8px;
      padding: 16px;
      box-shadow: 0 8px 24px rgba(10, 10, 10, 0.2);
      min-width: 320px;
      max-width: 400px;
      pointer-events: auto;
      z-index: 1000000;
      animation: dialogSlide 200ms cubic-bezier(0.23, 1, 0.32, 1);
    `;
    
    dialog.innerHTML = `
      <div style="margin-bottom: 12px;">
        <label style="display: block; font-size: 13px; font-weight: 600; color: #1a3a3a; margin-bottom: 6px;">
          Your feedback:
        </label>
        <textarea 
          class="feedback-input" 
          placeholder="Describe the issue or improvement..."
          style="width: 100%; min-height: 80px; padding: 10px; border: 1px solid #e0dace; border-radius: 6px; font: 400 14px var(--font, sans-serif); color: #0a0a0a; resize: vertical;"
        ></textarea>
      </div>
      <div style="display: flex; gap: 8px; justify-content: flex-end;">
        <button class="feedback-cancel" style="background: white; color: #3a3a3a; border: 1px solid #e0dace; border-radius: 6px; padding: 8px 16px; font-size: 13px; font-weight: 600; cursor: pointer;">
          Cancel
        </button>
        <button class="feedback-save" style="background: #1a3a3a; color: white; border: none; border-radius: 6px; padding: 8px 16px; font-size: 13px; font-weight: 600; cursor: pointer;">
          Save
        </button>
      </div>
    `;
    
    return dialog;
  }

  // Show annotation details
  function showAnnotationDialog(annotation, marker) {
    const dialog = document.createElement('div');
    dialog.className = 'feedback-view-dialog';
    const rect = marker.getBoundingClientRect();
    dialog.style.cssText = `
      position: fixed;
      left: ${rect.right + 12}px;
      top: ${rect.top}px;
      background: white;
      border: 2px solid #1a3a3a;
      border-radius: 8px;
      padding: 16px;
      box-shadow: 0 8px 24px rgba(10, 10, 10, 0.2);
      min-width: 280px;
      max-width: 360px;
      pointer-events: auto;
      z-index: 1000001;
      animation: dialogSlide 200ms cubic-bezier(0.23, 1, 0.32, 1);
    `;
    
    dialog.innerHTML = `
      <div style="margin-bottom: 12px;">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
          <span style="font-size: 12px; font-weight: 650; color: #1a3a3a; text-transform: uppercase; letter-spacing: 0.05em;">
            Note #${annotations.indexOf(annotation) + 1}
          </span>
          <span style="font-size: 11px; color: #6a6a6a;">
            ${new Date(annotation.timestamp).toLocaleString()}
          </span>
        </div>
        <div style="font-size: 14px; color: #0a0a0a; line-height: 1.5; white-space: pre-wrap;">
          ${escapeHtml(annotation.comment)}
        </div>
        <div style="margin-top: 8px; padding-top: 8px; border-top: 1px solid #e0dace; font-size: 12px; color: #6a6a6a;">
          Position: ${annotation.x}, ${annotation.y}<br>
          Page: ${annotation.page || window.location.pathname}
        </div>
      </div>
      <div style="display: flex; gap: 8px; justify-content: flex-end;">
        <button class="feedback-delete" style="background: white; color: #c0392b; border: 1px solid #c0392b; border-radius: 6px; padding: 6px 12px; font-size: 12px; font-weight: 600; cursor: pointer;">
          Delete
        </button>
        <button class="feedback-close" style="background: #1a3a3a; color: white; border: none; border-radius: 6px; padding: 6px 12px; font-size: 12px; font-weight: 600; cursor: pointer;">
          Close
        </button>
      </div>
    `;
    
    document.body.appendChild(dialog);
    
    dialog.querySelector('.feedback-close').onclick = () => dialog.remove();
    dialog.querySelector('.feedback-delete').onclick = () => {
      deleteAnnotation(annotation.id);
      dialog.remove();
    };
    
    // Close on outside click
    setTimeout(() => {
      const closeOnOutside = (e) => {
        if (!dialog.contains(e.target) && !marker.contains(e.target)) {
          dialog.remove();
          document.removeEventListener('click', closeOnOutside);
        }
      };
      document.addEventListener('click', closeOnOutside);
    }, 100);
  }

  // Add CSS animations
  const style = document.createElement('style');
  style.textContent = `
    @keyframes markerPop {
      0% { transform: scale(0) rotate(0deg); opacity: 0; }
      50% { transform: scale(1.2) rotate(180deg); }
      100% { transform: scale(1) rotate(360deg); opacity: 1; }
    }
    @keyframes dialogSlide {
      0% { transform: translateX(-10px); opacity: 0; }
      100% { transform: translateX(0); opacity: 1; }
    }
    .feedback-marker:hover {
      transform: scale(1.15);
      transition: transform 150ms cubic-bezier(0.23, 1, 0.32, 1);
    }
  `;
  document.head.appendChild(style);

  // Helper: escape HTML
  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  // Toggle feedback mode
  function toggleFeedbackMode() {
    feedbackMode = !feedbackMode;
    
    if (feedbackMode) {
      toggleBtn.style.background = 'linear-gradient(135deg, #22c55e 0%, #16a34a 100%)';
      toggleBtn.querySelector('span').textContent = 'Click to Annotate';
      controlPanel.style.display = 'flex';
      overlay.style.cursor = 'crosshair';
      overlay.style.pointerEvents = 'auto';
      document.body.style.cursor = 'crosshair';
    } else {
      toggleBtn.style.background = 'linear-gradient(135deg, #1a3a3a 0%, #264f4f 100%)';
      toggleBtn.querySelector('span').textContent = 'Feedback Mode';
      controlPanel.style.display = 'none';
      overlay.style.cursor = 'default';
      overlay.style.pointerEvents = 'none';
      document.body.style.cursor = '';
      
      // Remove any open dialogs
      document.querySelectorAll('.feedback-input-dialog, .feedback-view-dialog').forEach(d => d.remove());
    }
    
    updateAnnotationCount();
  }

  // Handle overlay click
  overlay.onclick = (e) => {
    if (!feedbackMode) return;
    if (e.target.classList.contains('feedback-marker')) return;
    if (e.target.closest('.feedback-input-dialog')) return;
    
    const x = e.clientX + window.scrollX;
    const y = e.clientY + window.scrollY;
    
    // Remove existing input dialogs
    document.querySelectorAll('.feedback-input-dialog').forEach(d => d.remove());
    
    // Create temporary marker
    const id = nextId++;
    const marker = createMarker(x, y, id);
    overlay.appendChild(marker);
    
    // Create input dialog
    const dialog = createInputDialog(e.clientX, e.clientY);
    document.body.appendChild(dialog);
    
    const input = dialog.querySelector('.feedback-input');
    const saveBtn = dialog.querySelector('.feedback-save');
    const cancelBtn = dialog.querySelector('.feedback-cancel');
    
    input.focus();
    
    // Save annotation
    const save = () => {
      const comment = input.value.trim();
      if (!comment) {
        marker.remove();
        dialog.remove();
        return;
      }
      
      annotations.push({
        id,
        x,
        y,
        comment,
        timestamp: Date.now(),
        page: window.location.pathname,
        url: window.location.href,
        viewport: { width: window.innerWidth, height: window.innerHeight }
      });
      
      localStorage.setItem(STORAGE_KEY, JSON.stringify(annotations));
      dialog.remove();
      updateAnnotationCount();
    };
    
    // Cancel annotation
    const cancel = () => {
      marker.remove();
      dialog.remove();
      nextId--; // Reuse this ID
    };
    
    saveBtn.onclick = save;
    cancelBtn.onclick = cancel;
    input.onkeydown = (e) => {
      if (e.key === 'Enter' && e.ctrlKey) save();
      if (e.key === 'Escape') cancel();
    };
  };

  // Delete annotation
  function deleteAnnotation(id) {
    annotations = annotations.filter(a => a.id !== id);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(annotations));
    renderAnnotations();
    updateAnnotationCount();
  }

  // Export annotations
  function exportAnnotations() {
    if (annotations.length === 0) {
      alert('No feedback annotations to export.');
      return;
    }
    
    const output = annotations.map((a, i) => {
      return `## Feedback #${i + 1}\n` +
             `- **Position**: (${a.x}, ${a.y})\n` +
             `- **Page**: ${a.page || 'unknown'}\n` +
             `- **URL**: ${a.url || 'unknown'}\n` +
             `- **Time**: ${new Date(a.timestamp).toLocaleString()}\n` +
             `- **Comment**: ${a.comment}\n\n`;
    }).join('');
    
    const blob = new Blob([output], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `docket-feedback-${Date.now()}.md`;
    a.click();
    URL.revokeObjectURL(url);
    
    // Also copy to clipboard
    navigator.clipboard.writeText(output).then(() => {
      alert(`Exported ${annotations.length} feedback notes!\n\nFile downloaded and copied to clipboard.`);
    });
  }

  // Clear all annotations
  function clearAnnotations() {
    if (!confirm(`Delete all ${annotations.length} feedback notes?`)) return;
    
    annotations = [];
    localStorage.removeItem(STORAGE_KEY);
    renderAnnotations();
    updateAnnotationCount();
  }

  // Update annotation count
  function updateAnnotationCount() {
    const countEl = controlPanel.querySelector('span');
    if (countEl) {
      countEl.textContent = `${annotations.length} notes`;
    }
  }

  // Render existing annotations
  function renderAnnotations() {
    overlay.querySelectorAll('.feedback-marker').forEach(m => m.remove());
    
    const currentPage = window.location.pathname;
    annotations
      .filter(a => !a.page || a.page === currentPage)
      .forEach(a => {
        const marker = createMarker(a.x, a.y, a.id);
        overlay.appendChild(marker);
      });
  }

  // Keyboard shortcuts
  document.addEventListener('keydown', (e) => {
    // Ignore if typing in input
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
    
    if (e.key.toLowerCase() === 'f' && !e.ctrlKey && !e.metaKey) {
      e.preventDefault();
      toggleFeedbackMode();
    }
    if (e.key.toLowerCase() === 'e' && !e.ctrlKey && !e.metaKey) {
      e.preventDefault();
      exportAnnotations();
    }
    if (e.key.toLowerCase() === 'c' && !e.ctrlKey && !e.metaKey && feedbackMode) {
      e.preventDefault();
      clearAnnotations();
    }
    if (e.key === 'Escape' && feedbackMode) {
      toggleFeedbackMode();
    }
  });

  // Button events
  toggleBtn.onclick = toggleFeedbackMode;
  controlPanel.querySelector('#export-feedback').onclick = exportAnnotations;
  controlPanel.querySelector('#clear-feedback').onclick = clearAnnotations;

  // Initial render
  renderAnnotations();
  
  console.log('✓ Feedback overlay system loaded');
  console.log('  Press F to toggle feedback mode');
  console.log('  Press E to export annotations');
  console.log('  Press C to clear all annotations');
})();
