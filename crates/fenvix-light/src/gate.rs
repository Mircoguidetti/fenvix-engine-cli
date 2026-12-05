//! F-1's gate: only a frozen install keeps a copy (component 1, the same rule as `fcopy.py:frozen`).

pub const FROZEN: [&str; 3] = ["npm ci", "pnpm install --frozen-lockfile", "yarn install --immutable"];

/// Ok when every install command is a frozen install, or a pinned global install of a package manager
/// (`npm install -g pnpm@9.12.0`). Err(the first command that is not).
pub fn frozen(cmds: &[String]) -> Result<(), String> {
    if cmds.is_empty() {
        return Err("no install command".into());
    }
    for c in cmds {
        let ws: Vec<&str> = c.split_whitespace().collect();
        let norm = ws.join(" ");
        if FROZEN.iter().any(|f| norm == *f || (norm.starts_with(f) && frozen_flags(&norm[f.len()..]))) {
            continue;
        }
        if ws.len() == 4 && ws[0] == "npm" && ws[1] == "install" && ws[2] == "-g" {
            if let Some((name, ver)) = ws[3].rsplit_once('@') {
                if matches!(name, "pnpm" | "yarn" | "npm") && exact_version(ver) {
                    continue;
                }
            }
        }
        return Err(c.clone());
    }
    Ok(())
}

/// Extra flags after a frozen command that do not change what is installed: only output and audit flags.
fn frozen_flags(rest: &str) -> bool {
    rest.split_whitespace().all(|f| matches!(f, "--no-audit" | "--no-fund" | "--silent" | "--loglevel=error" | "--prefer-offline"))
        && !rest.is_empty()
}

fn exact_version(v: &str) -> bool {
    let core = v.split(['-', '+']).next().unwrap_or("");
    let parts: Vec<&str> = core.split('.').collect();
    parts.len() == 3 && parts.iter().all(|p| !p.is_empty() && p.bytes().all(|c| c.is_ascii_digit()))
}

#[cfg(test)]
mod tests {
    use super::frozen;
    fn v(x: &[&str]) -> Vec<String> {
        x.iter().map(|s| s.to_string()).collect()
    }
    #[test]
    fn gate() {
        assert!(frozen(&v(&["npm ci"])).is_ok());
        assert!(frozen(&v(&["npm ci --no-audit --no-fund"])).is_ok());
        assert!(frozen(&v(&["npm install -g pnpm@9.12.0", "pnpm install --frozen-lockfile"])).is_ok());
        assert!(frozen(&v(&["yarn install --immutable"])).is_ok());
        assert!(frozen(&v(&["npm install"])).is_err());
        assert!(frozen(&v(&["npm ci --ignore-scripts"])).is_err());
        assert!(frozen(&v(&["npm install -g pnpm@^9"])).is_err());
        assert!(frozen(&v(&["npm install -g pnpm@latest"])).is_err());
        assert!(frozen(&v(&["pnpm install"])).is_err());
        assert!(frozen(&v(&[])).is_err());
    }
}
