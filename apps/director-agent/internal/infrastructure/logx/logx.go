package logx

import (
	"fmt"
	"io"
	"log"
	"net/url"
	"os"
	"path/filepath"
	"strings"
)

const maxBytes int64 = 8 << 20

// PublicURL is safe to write in a log: no user, no query (tokens live there).
func PublicURL(raw string) string {
	u, err := url.Parse(strings.TrimSpace(raw))
	if err != nil || u.Host == "" && u.Path == "" {
		return "(unparsed)"
	}
	u.User = nil
	u.RawQuery = ""
	u.Fragment = ""
	return u.String()
}

// Setup sends the standard logger to stderr and to logs/<component>.log.
// A missing log file does not stop the process: the error is returned and stderr still works.
func Setup(component string) (io.Closer, error) {
	log.SetFlags(log.Ldate | log.Ltime | log.Lmicroseconds)
	log.SetPrefix("director-agent ")
	dir, err := logDir()
	if err != nil {
		return noopCloser{}, err
	}
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return noopCloser{}, err
	}
	path := filepath.Join(dir, component+".log")
	rotate(path)
	f, err := os.OpenFile(path, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o644)
	if err != nil {
		return noopCloser{}, err
	}
	log.SetOutput(io.MultiWriter(os.Stderr, f))
	log.Printf("log file %s", path)
	return f, nil
}

func Dir() (string, error) { return logDir() }

func logDir() (string, error) {
	if v := strings.TrimSpace(os.Getenv("STK_LOG_DIR")); v != "" {
		return v, nil
	}
	cwd, err := os.Getwd()
	if err != nil {
		return "", err
	}
	dir := cwd
	for {
		if isRepoRoot(dir) {
			return filepath.Join(dir, "logs"), nil
		}
		parent := filepath.Dir(dir)
		if parent == dir {
			break
		}
		dir = parent
	}
	return filepath.Join(cwd, "logs"), nil
}

func isRepoRoot(dir string) bool {
	launch := filepath.Join(dir, "docs", "launch")
	api := filepath.Join(dir, "apps", "api")
	info, err := os.Stat(launch)
	if err != nil || !info.IsDir() {
		return false
	}
	info, err = os.Stat(api)
	return err == nil && info.IsDir()
}

func rotate(path string) {
	info, err := os.Stat(path)
	if err != nil || info.Size() < maxBytes {
		return
	}
	backup := path + ".1"
	_ = os.Remove(backup)
	if err := os.Rename(path, backup); err != nil {
		fmt.Fprintf(os.Stderr, "log rotate %s: %v\n", path, err)
	}
}

type noopCloser struct{}

func (noopCloser) Close() error { return nil }
