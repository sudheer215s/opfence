package setup

import (
	"path/filepath"
	"strings"
)

// Unstable reports why exe, the opfence program an agent's settings would
// name, should not be recorded there, or "" when it can be. Settings outlive
// a cached or temporary copy (npx, uvx, go run), and a program inside the
// project is one the agent can replace, so the agent would decide its own
// calls.
//
// cwd is the current folder, home the user's home and temp the folders whose
// contents may be deleted at any time; empty names are skipped. The path is
// checked as given and with its symbolic links resolved.
func Unstable(exe, cwd, home string, temp []string) string {
	paths := bothForms(exe)
	for _, p := range paths {
		for _, part := range strings.Split(filepath.ToSlash(p), "/") {
			switch part {
			case "_npx", "archive-v0", "environments-v2": // npx; uvx and uv run
				return "it is in a package runner's cache, which may be deleted at any time"
			}
		}
		for _, t := range temp {
			for _, dir := range bothForms(t) {
				if inside(p, dir) {
					return "it is in " + t + ", whose contents may be deleted at any time"
				}
			}
		}
	}
	for _, dir := range bothForms(cwd) {
		// Run from the home folder or above, the current folder is no
		// project: ~/go/bin and ~/.local/bin are in it.
		if holdsHome(dir, home) {
			return ""
		}
	}
	for _, p := range paths {
		for _, dir := range bothForms(cwd) {
			if inside(p, dir) {
				return "it is in the current folder, where an agent working on this project can replace it"
			}
		}
	}
	return ""
}

func holdsHome(dir, home string) bool {
	for _, h := range bothForms(home) {
		if h == dir || inside(h, dir) {
			return true
		}
	}
	return false
}

// bothForms returns path as given and, when different, with its symbolic
// links resolved (macOS's /tmp and /var are links). None for an empty path.
func bothForms(path string) []string {
	if path == "" {
		return nil
	}
	out := []string{filepath.Clean(path)}
	if r, err := filepath.EvalSymlinks(path); err == nil && r != out[0] {
		out = append(out, r)
	}
	return out
}

// inside reports whether path is below dir.
func inside(path, dir string) bool {
	rel, err := filepath.Rel(dir, path)
	return err == nil && rel != "." && rel != ".." && !strings.HasPrefix(rel, ".."+string(filepath.Separator))
}
