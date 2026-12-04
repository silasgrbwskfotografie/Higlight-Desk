//go:build !windows

package core

import "os/exec"

func prepareCmd(cmd *exec.Cmd) {}
func afterStart(cmd *exec.Cmd)  {}
