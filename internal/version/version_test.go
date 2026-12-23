package version

import (
	"runtime/debug"
	"testing"
)

func TestNumber(t *testing.T) {
	info := func(v string, settings ...debug.BuildSetting) *debug.BuildInfo {
		return &debug.BuildInfo{Main: debug.Module{Version: v}, Settings: settings}
	}
	checkout := debug.BuildSetting{Key: "vcs.revision", Value: "0dec424"}
	for _, c := range []struct {
		name, flag string
		info       *debug.BuildInfo
		want       string
	}{
		{"go install of a tag", "dev", info("v0.1.0"), "0.1.0"},
		{"go install of a commit", "dev", info("v0.0.0-20261031080942-0dec4242cabc"), "0.0.0-20261031080942-0dec4242cabc"},
		{"a checkout", "dev", info("v0.1.1-0.20261031080942-0dec4242cabc+dirty", checkout), "dev"},
		{"a build without version control", "dev", info("(devel)"), "dev"},
		{"no build information", "dev", nil, "dev"},
		{"a release build", "0.2.0", info("v0.1.0"), "0.2.0"},
	} {
		old := Version
		Version = c.flag
		if got := number(c.info); got != c.want {
			t.Errorf("%s: got %q, want %q", c.name, got, c.want)
		}
		Version = old
	}
}
