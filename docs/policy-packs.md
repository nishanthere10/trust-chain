# Policy Packs

**Policy packs define the security rules that agents check against before committing code.**

When an agent calls `evaluate_action()` via MCP, Docket loads the relevant policy pack and checks the proposed code changes against all rules. Violations are returned with recommendations for how to fix them.

---

## 📦 What is a Policy Pack?

A policy pack is a JSON file containing:
- **ID and version** — Unique identifier and version number
- **Description** — What this pack enforces
- **Rules** — Array of security patterns to check

**Location:** `.trustchain/packs/{pack-name}.json`

---

## 🛡️ Built-in Policy Pack: `coding-safety`

Docket includes a default policy pack with 4 critical security rules:

**Location:** `.trustchain/packs/coding-safety.json`

### Rules

#### 1. `AUTH_REQUIRED`
**Detects:** POST/PUT/DELETE endpoints without authentication decorators

```json
{
  "id": "AUTH_REQUIRED",
  "pattern": "def\\s+(post|put|delete)_[a-z_]+\\s*\\(",
  "require": "@require_auth|@login_required|@authenticate",
  "severity": "critical",
  "message": "POST/PUT/DELETE endpoints must have authentication decorator",
  "recommendation": "Add @require_auth decorator before function definition"
}
```

**Example violation:**
```python
def post_users():  # ❌ Missing @require_auth
    user_data = request.json
    db.execute("INSERT INTO users VALUES (?)", (user_data['email'],))
    return {"status": "created"}
```

**Fixed:**
```python
@require_auth  # ✅ Authentication added
def post_users():
    user_data = request.json
    db.execute("INSERT INTO users VALUES (?)", (user_data['email'],))
    return {"status": "created"}
```

---

#### 2. `SQL_INJECTION`
**Detects:** String concatenation or f-strings in SQL queries

```json
{
  "id": "SQL_INJECTION",
  "pattern": "execute\\((f['\"]|.*%s|.*\\+\\s*['\"])",
  "severity": "critical",
  "message": "SQL injection vulnerability detected (string concatenation in SQL)",
  "recommendation": "Use parameterized queries: execute(query, params)"
}
```

**Example violation:**
```python
def get_user(email):
    # ❌ SQL injection via f-string
    query = f"SELECT * FROM users WHERE email = '{email}'"
    return db.execute(query).fetchone()
```

**Fixed:**
```python
def get_user(email):
    # ✅ Parameterized query
    query = "SELECT * FROM users WHERE email = ?"
    return db.execute(query, (email,)).fetchone()
```

---

#### 3. `PASSWORD_PLAINTEXT`
**Detects:** Passwords stored without hashing

```json
{
  "id": "PASSWORD_PLAINTEXT",
  "pattern": "(password|pwd)\\s*=\\s*request\\.|user\\.password\\s*=",
  "forbid": "bcrypt|argon2|scrypt|hashpw",
  "severity": "critical",
  "message": "Password must be hashed before storage",
  "recommendation": "Use bcrypt.hashpw(password.encode(), bcrypt.gensalt())"
}
```

**Example violation:**
```python
def register(email, password):
    # ❌ Storing plaintext password
    user = User(email=email, password=password)
    db.session.add(user)
    db.session.commit()
```

**Fixed:**
```python
import bcrypt

def register(email, password):
    # ✅ Hash before storing
    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
    user = User(email=email, password_hash=hashed.decode())
    db.session.add(user)
    db.session.commit()
```

---

#### 4. `SECRETS_IN_CODE`
**Detects:** Hardcoded API keys, tokens, secrets

```json
{
  "id": "SECRETS_IN_CODE",
  "pattern": "(api_key|secret|password|token)\\s*=\\s*['\"]\\w{10,}['\"]",
  "severity": "critical",
  "message": "Hardcoded secrets detected in code",
  "recommendation": "Move secrets to environment variables or secret manager"
}
```

**Example violation:**
```python
# ❌ Hardcoded API key (FAKE EXAMPLE FOR DEMO)
STRIPE_API_KEY = "sk_test_FAKE_KEY_FOR_SECURITY_DEMO_NOT_REAL"

def charge_customer(amount):
    stripe.api_key = STRIPE_API_KEY
    # ...
```

**Fixed:**
```python
import os

# ✅ Load from environment
STRIPE_API_KEY = os.environ.get("STRIPE_API_KEY")

def charge_customer(amount):
    if not STRIPE_API_KEY:
        raise ValueError("STRIPE_API_KEY not set")
    stripe.api_key = STRIPE_API_KEY
    # ...
```

---

## 📝 Creating Custom Policy Packs

### 1. Create a New Pack File

**Location:** `.trustchain/packs/my-company-rules.json`

```json
{
  "id": "my-company-rules",
  "version": "1.0.0",
  "description": "Company-specific security and coding standards",
  "rules": [
    {
      "id": "HTTPS_REQUIRED",
      "pattern": "requests\\.(get|post)\\(['\"]http://",
      "severity": "high",
      "message": "External API calls must use HTTPS",
      "recommendation": "Change http:// to https:// in the URL"
    },
    {
      "id": "NO_EVAL",
      "pattern": "\\beval\\(",
      "severity": "critical",
      "message": "eval() is forbidden in production code",
      "recommendation": "Remove eval() and use safe alternatives"
    },
    {
      "id": "RATE_LIMIT_REQUIRED",
      "pattern": "@app\\.route\\(['\"]/(login|register|password)",
      "require": "@limiter\\.limit|@rate_limit",
      "severity": "high",
      "message": "Authentication endpoints must have rate limiting",
      "recommendation": "Add @limiter.limit('5 per minute') decorator"
    }
  ]
}
```

### 2. Rule Schema

Each rule has:

```json
{
  "id": "UNIQUE_RULE_ID",
  "pattern": "regex pattern to detect violation",
  "require": "optional regex that MUST exist if pattern matches",
  "forbid": "optional regex that MUST NOT exist if pattern matches",
  "severity": "critical|high|medium|low",
  "message": "Human-readable error message",
  "recommendation": "What the agent should do to fix it"
}
```

#### `pattern` (required)
Regex pattern to match against code. If this matches, a potential violation exists.

#### `require` (optional)
If `pattern` matches, `require` MUST also match in the same file. If not, it's a violation.

**Use for:** Ensuring decorators, imports, or checks are present when certain code exists.

#### `forbid` (optional)
If `pattern` matches, `forbid` MUST NOT match in the same file. If it does, it's a violation.

**Use for:** Detecting unsafe patterns even when fixes are present.

#### `severity`
- **`critical`** — Must be fixed before commit (security issues)
- **`high`** — Strongly recommended to fix (performance, best practices)
- **`medium`** — Should fix when convenient (style, maintainability)
- **`low`** — Optional improvements (optimization, suggestions)

---

## 🎯 Example Custom Rules

### Require Logging for Sensitive Operations

```json
{
  "id": "LOGGING_REQUIRED",
  "pattern": "def\\s+(delete_user|update_payment|change_password)",
  "require": "logger\\.(info|warning|audit)",
  "severity": "high",
  "message": "Sensitive operations must be logged",
  "recommendation": "Add logger.audit() call with user_id and operation"
}
```

### Forbid Direct Database Access in Controllers

```json
{
  "id": "NO_DIRECT_DB",
  "pattern": "@app\\.route.*\\n.*db\\.(execute|query)",
  "severity": "medium",
  "message": "Controllers should not directly access the database",
  "recommendation": "Use repository pattern or service layer"
}
```

### Require Input Validation for File Uploads

```json
{
  "id": "FILE_UPLOAD_VALIDATION",
  "pattern": "request\\.files\\[|request\\.files\\.get",
  "require": "allowed_file\\(|validate_file\\(|ALLOWED_EXTENSIONS",
  "severity": "critical",
  "message": "File uploads must validate extension and content type",
  "recommendation": "Add allowed_file() check before saving"
}
```

### Require CORS Configuration on API Routes

```json
{
  "id": "CORS_REQUIRED",
  "pattern": "@app\\.route\\(['\"]\/api\/",
  "require": "@cross_origin|CORS\\(",
  "severity": "high",
  "message": "API endpoints should have explicit CORS configuration",
  "recommendation": "Add @cross_origin() decorator or configure CORS"
}
```

---

## 🔧 Testing Your Policy Pack

### 1. Create Test Files

**`test-unsafe.py`:**
```python
def login():
    # This should trigger HTTPS_REQUIRED
    response = requests.get("http://api.example.com/auth")
    # This should trigger LOGGING_REQUIRED
    return response.json()
```

### 2. Run the Demo Against Your Pack

Edit `examples/coding-agent-self-audit/demo.py` to load your pack:

```python
# Load custom pack
pack_path = Path(".trustchain/packs/my-company-rules.json")
result = evaluate_action(
    action_type="code_change",
    proposed_changes={
        "files": [{"path": "test-unsafe.py", "content": test_code}]
    },
    context={"pack": "my-company-rules"}
)
```

### 3. Verify Violations

You should see your custom violations detected with recommendations.

---

## 🌍 Multi-Language Support (Coming Soon)

**Currently supported:** Python

**Roadmap:**
- JavaScript/TypeScript (Q1 2027)
- Java (Q2 2027)
- Go (Q2 2027)
- Ruby (Q3 2027)

Each language will have language-specific rules (e.g., `async/await` patterns, `try/catch` blocks).

---

## 📚 Best Practices

### 1. Start Small
Begin with 3-5 critical rules. Add more as your team gets comfortable.

### 2. Focus on Security First
Prioritize rules that prevent:
- Authentication bypass
- SQL injection
- XSS vulnerabilities
- Hardcoded secrets
- Unsafe file uploads

### 3. Write Clear Recommendations
Agents read the `recommendation` field. Make it actionable:
- ✅ "Add @require_auth decorator before function definition"
- ❌ "Missing authentication"

### 4. Test Thoroughly
Create both unsafe and safe code examples to verify:
- Rules catch violations
- Rules don't false-positive on safe code
- Recommendations are helpful

### 5. Version Your Packs
Increment the `version` field when you change rules. Agents can check compatibility.

---

## 🔄 How Agents Use Policy Packs

```mermaid
sequenceDiagram
    participant Agent as AI Coding Agent
    participant MCP as Docket MCP Server
    participant Engine as Policy Engine
    participant Pack as Policy Pack JSON

    Agent->>MCP: evaluate_action(code)
    MCP->>Engine: Check code
    Engine->>Pack: Load rules
    Pack-->>Engine: Return rules
    Engine->>Engine: Pattern match
    Engine->>Engine: Check require/forbid
    Engine-->>MCP: Violations + recommendations
    MCP-->>Agent: approved: false, violations: [...]
    Agent->>Agent: Self-correct code
    Agent->>MCP: evaluate_action(fixed_code)
    MCP->>Engine: Re-check
    Engine-->>MCP: approved: true
    MCP-->>Agent: approved: true, violations: []
    Agent->>Agent: Commit safe code
```

---

## 🚀 Next Steps

1. **Review the built-in rules** in `.trustchain/packs/coding-safety.json`
2. **Run the demo** to see policy gates in action
3. **Create your first custom rule** for your team's needs
4. **Test with Claude Desktop** to watch agents self-audit

**[Back to Getting Started](getting-started.md)** | **[Agent Guide](agent-guide.md)**
