// Package version reports the build's version information.
package version

import (
	"fmt"
	"runtime"
	"runtime/debug"
	"strings"
)

// Set at release time with -ldflags "-X github.com/sudheer215s/opfence/internal/version.Version=v0.1.0".
var (
	Version = "dev"
	Commit  = ""
)

// number is the version to report: the release build's, or for a binary built
// by "go install module@version", which sets no flags, the module's version. A
// build from a checkout stays "dev"; its commit says what it is.
func number(info *debug.BuildInfo) string {
	if Version != "dev" || info == nil {
		return Version
	}
	for _, s := range info.Settings {
		if s.Key == "vcs.revision" {
			return Version
		}
	}
	if v := info.Main.Version; strings.HasPrefix(v, "v") {
		return v[1:] // as GoReleaser writes it
	}
	return Version
}

// String returns a one-line description of the build.
func String() string {
	info, _ := debug.ReadBuildInfo()
	commit := Commit
	if commit == "" {
		commit = vcsRevision(info)
	}
	if commit == "" {
		commit = "unknown"
	}
	return fmt.Sprintf("opfence %s (commit %s, %s, %s/%s)", number(info), commit, runtime.Version(), runtime.GOOS, runtime.GOARCH)
}

func vcsRevision(info *debug.BuildInfo) string {
	if info == nil {
		return ""
	}
	var rev string
	var dirty bool
	for _, s := range info.Settings {
		switch s.Key {
		case "vcs.revision":
			rev = s.Value
		case "vcs.modified":
			dirty = s.Value == "true"
		}
	}
	if len(rev) > 12 {
		rev = rev[:12]
	}
	if rev != "" && dirty {
		rev += "-dirty"
	}
	return rev
}
