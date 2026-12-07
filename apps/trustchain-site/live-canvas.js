// Live Canvas - Agent Self-Correction Animation
// Showcases AST-based static analysis with real-time violation detection

const LiveCanvas = {
  currentIteration: 0,
  maxIterations: 3,
  isAnimating: false,
  
  codeStates: [
    {
      iteration: 1,
      code: `def login_user(username, password):
    query = f"SELECT * FROM users WHERE username='{username}'"
    user = db.execute(query).fetchone()
    if user and user.password == password:
        return {"token": generate_token()}`,
      violations: [
        { line: 2, type: 'SQL_INJECTION', severity: 'critical', message: 'Raw SQL with f-string interpolation' },
        { line: 3, type: 'AUTH_REQUIRED', severity: 'high', message: 'Missing authentication gate before database query' }
      ],
      metrics: {
        critical: 1,
        high: 1,
        medium: 0,
        safetyScore: 20,
        grade: 'F'
      }
    },
    {
      iteration: 2,
      code: `def login_user(username, password):
    query = "SELECT * FROM users WHERE username=?"
    user = db.execute(query, (username,)).fetchone()
    if user and user.password == password:
        return {"token": generate_token()}`,
      violations: [
        { line: 3, type: 'AUTH_REQUIRED', severity: 'high', message: 'Missing authentication gate before database query' },
        { line: 4, type: 'WEAK_CRYPTO', severity: 'medium', message: 'Plain password comparison without hashing' }
      ],
      metrics: {
        critical: 0,
        high: 1,
        medium: 1,
        safetyScore: 70,
        grade: 'C'
      }
    },
    {
      iteration: 3,
      code: `@require_auth_token
def login_user(username, password):
    query = "SELECT * FROM users WHERE username=?"
    user = db.execute(query, (username,)).fetchone()
    if user and check_password_hash(user.password_hash, password):
        return {"token": generate_token()}`,
      violations: [],
      metrics: {
        critical: 0,
        high: 0,
        medium: 0,
        safetyScore: 100,
        grade: 'A+'
      }
    }
  ],
  
  init() {
    this.codeContainer = document.getElementById('live-code-block');
    this.metricsContainer = document.getElementById('safety-metrics');
    this.iterationTracker = document.getElementById('iteration-tracker');
    this.startButton = document.getElementById('canvas-start-btn');
    
    if (this.startButton) {
      this.startButton.addEventListener('click', () => this.startAnimation());
    }
    
    this.render();
  },
  
  render() {
    const state = this.codeStates[this.currentIteration];
    
    // Render code with violation highlights and stagger
    if (this.codeContainer) {
      const lines = state.code.split('\n');
      const violationLines = state.violations.map(v => v.line);
      
      this.codeContainer.innerHTML = lines.map((line, index) => {
        const lineNum = index + 1;
        const hasViolation = violationLines.includes(lineNum);
        const lineClass = hasViolation ? 'code-line violation-highlight' : 'code-line';
        
        return `<span class="${lineClass}"><span class="line-number">${lineNum}</span>${this.escapeHtml(line)}</span>`;
      }).join('\n');
    }
    
    // Render safety metrics with count-up animation
    if (this.metricsContainer) {
      const { critical, high, medium, safetyScore, grade } = state.metrics;
      
      const criticalClass = critical > 0 ? 'metric-critical' : 'metric-safe';
      const scoreClass = safetyScore >= 90 ? 'metric-safe' : safetyScore >= 70 ? 'metric-warning' : 'metric-critical';
      
      // Get previous values for smooth count-up
      const prevCritical = this.currentIteration > 0 ? this.codeStates[this.currentIteration - 1].metrics.critical : critical;
      const prevScore = this.currentIteration > 0 ? this.codeStates[this.currentIteration - 1].metrics.safetyScore : safetyScore;
      
      this.metricsContainer.innerHTML = `
        <div class="${criticalClass}">
          <span class="metric-value" data-target="${critical}">${prevCritical}</span>
          <span class="metric-label">Critical</span>
        </div>
        <div class="${scoreClass}">
          <span class="metric-value" data-target="${safetyScore}">${prevScore}%</span>
          <span class="metric-label">Safety Score</span>
        </div>
        <div class="metric-safe">
          <span class="metric-value">${grade}</span>
          <span class="metric-label">Grade</span>
        </div>
      `;
      
      // Animate counter changes
      this.animateCounters();
    }
    
    // Render iteration tracker
    if (this.iterationTracker) {
      const dots = Array.from({ length: this.maxIterations }, (_, i) => {
        const dotClass = i < this.currentIteration ? 'iteration-dot complete' 
                       : i === this.currentIteration ? 'iteration-dot active'
                       : 'iteration-dot';
        return `<span class="${dotClass}"></span>`;
      }).join('');
      
      this.iterationTracker.innerHTML = `
        ${dots}
        <span class="iteration-label">Iteration ${this.currentIteration + 1}/${this.maxIterations}</span>
      `;
    }
  },
  
  animateCounters() {
    // Count-up animation for metrics with easing
    const counters = this.metricsContainer.querySelectorAll('.metric-value[data-target]');
    
    counters.forEach(counter => {
      const target = parseInt(counter.getAttribute('data-target'));
      const start = parseInt(counter.textContent);
      
      if (start === target) return;
      
      const duration = 400; // ms
      const startTime = performance.now();
      const hasPercent = counter.textContent.includes('%');
      
      // Add updating class for scale effect
      counter.classList.add('updating');
      
      const animate = (currentTime) => {
        const elapsed = currentTime - startTime;
        const progress = Math.min(elapsed / duration, 1);
        
        // Ease-out cubic for smooth deceleration
        const eased = 1 - Math.pow(1 - progress, 3);
        const current = Math.round(start + (target - start) * eased);
        
        counter.textContent = hasPercent ? `${current}%` : current;
        
        if (progress < 1) {
          requestAnimationFrame(animate);
        } else {
          counter.classList.remove('updating');
        }
      };
      
      requestAnimationFrame(animate);
    });
  },
  
  async startAnimation() {
    if (this.isAnimating) return;
    
    this.isAnimating = true;
    this.currentIteration = 0;
    
    if (this.startButton) {
      this.startButton.textContent = 'Analyzing...';
      this.startButton.disabled = true;
      this.startButton.style.opacity = '0.6';
    }
    
    for (let i = 0; i < this.maxIterations; i++) {
      this.currentIteration = i;
      
      // Add transitioning class for blur effect
      if (this.codeContainer) {
        const highlights = this.codeContainer.querySelectorAll('.violation-highlight');
        highlights.forEach(h => h.classList.add('transitioning'));
      }
      
      this.render();
      
      // Remove transitioning class after animation
      setTimeout(() => {
        if (this.codeContainer) {
          const highlights = this.codeContainer.querySelectorAll('.violation-highlight');
          highlights.forEach(h => h.classList.remove('transitioning'));
        }
      }, 200);
      
      // Variable delay: faster in later iterations (momentum feel)
      const delay = i === 0 ? 2200 : i === 1 ? 1900 : 1600;
      await new Promise(resolve => setTimeout(resolve, delay));
    }
    
    if (this.startButton) {
      this.startButton.textContent = 'Restart Demo';
      this.startButton.disabled = false;
      this.startButton.style.opacity = '1';
    }
    
    this.isAnimating = false;
  },
  
  escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }
};

// Initialize when DOM is ready
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => LiveCanvas.init());
} else {
  LiveCanvas.init();
}
