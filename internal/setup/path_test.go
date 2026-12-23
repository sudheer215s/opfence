package setup

import (
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

func TestUnstable(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("POSIX paths")
	}
	const home, project = "/home/u", "/home/u/work/app"
	temp := []string{"/scratch/tmp", "", "/home/u/.cache"}
	for _, c := range []struct{ name, exe, cwd, want string }{
		{"Homebrew", "/opt/homebrew/bin/opfence", project, ""},
		{"go install", "/home/u/go/bin/opfence", project, ""},
		{"go install, set up from home", "/home/u/go/bin/opfence", home, ""},
		{"go install, set up from above home", "/home/u/go/bin/opfence", "/home", ""},
		{"uv tool or pipx", "/home/u/.local/bin/opfence", project, ""},
		{"npm install -g", "/usr/lib/node_modules/@opfence/linux-x64/bin/opfence", project, ""},
		{"a sibling with the project's name as prefix", "/home/u/work/app2/opfence", project, ""},
		{"no current folder", "/usr/bin/opfence", "", ""},
		{"npx", "/home/u/.npm/_npx/ab12/node_modules/@opfence/linux-x64/bin/opfence", project, "cache"},
		{"npx, from home", "/home/u/.npm/_npx/ab12/node_modules/@opfence/linux-x64/bin/opfence", home, "cache"},
		{"uvx with its cache moved", "/data/uv/archive-v0/x1/bin/opfence", project, "cache"},
		{"a cache folder", "/home/u/.cache/pnpm/dlx/1/opfence", project, "deleted at any time"},
		{"a temporary folder", "/scratch/tmp/go-build1/exe/opfence", project, "/scratch/tmp"},
		{"npm install in the project", project + "/node_modules/@opfence/linux-x64/bin/opfence", project, "current folder"},
		{"a virtual environment in the project", project + "/.venv/bin/opfence", project, "current folder"},
	} {
		got := Unstable(c.exe, c.cwd, home, temp)
		if (c.want == "") != (got == "") || !strings.Contains(got, c.want) {
			t.Errorf("%s: got %q, want %q", c.name, got, c.want)
		}
	}
}

// A link outside the project does not make a program inside it safe.
func TestUnstableFollowsLinks(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("symbolic links need privileges")
	}
	root := t.TempDir()
	project, bin := filepath.Join(root, "app"), filepath.Join(root, "bin")
	for _, d := range []string{project, bin} {
		if err := os.Mkdir(d, 0o755); err != nil {
			t.Fatal(err)
		}
	}
	real, link := filepath.Join(project, "opfence"), filepath.Join(bin, "opfence")
	if err := os.WriteFile(real, nil, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.Symlink(real, link); err != nil {
		t.Fatal(err)
	}
	if got := Unstable(link, project, "/home/u", nil); !strings.Contains(got, "current folder") {
		t.Errorf("got %q", got)
	}
}
