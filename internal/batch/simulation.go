package batch

import (
	"context"
	"os"
	"path/filepath"
)

// Simulation holds the output and graph artifacts from crm_simulate.
type Simulation struct {
	Summary []byte
	Graph   []byte
	Dot     []byte
}

// Simulate runs crm_simulate with a private CIB snapshot. It passes the result
// CIB to storeResult before collecting graph artifacts.
func (run Runner) Simulate(ctx context.Context, eventArgs []string, prepare func(string) error, snapshot func() ([]byte, error), storeResult func([]byte) error) (Simulation, error) {
	directory, err := os.MkdirTemp("", "hawk-batch-sim-")
	if err != nil {
		return Simulation{}, err
	}
	defer os.RemoveAll(directory)

	if prepare != nil {
		if err := prepare(directory); err != nil {
			return Simulation{}, err
		}
	}
	initial, err := snapshot()
	if err != nil {
		return Simulation{}, err
	}
	input := filepath.Join(directory, "input.xml")
	if err := os.WriteFile(input, initial, 0600); err != nil {
		return Simulation{}, err
	}
	if prepare != nil {
		if err := prepare(input); err != nil {
			return Simulation{}, err
		}
	}

	graph := filepath.Join(directory, "graph.xml")
	dot := filepath.Join(directory, "graph.dot")
	result := filepath.Join(directory, "result.xml")
	args := append([]string{"-S", "--xml-file", input, "-G", graph, "-D", dot, "-O", result}, eventArgs...)
	var simulation Simulation
	simulation.Summary, err = run(ctx, false, "crm_simulate", args, "")
	if err != nil {
		return Simulation{}, err
	}
	resultXML, err := os.ReadFile(result)
	if err != nil {
		return Simulation{}, err
	}
	if err := storeResult(resultXML); err != nil {
		return Simulation{}, err
	}
	simulation.Graph, err = os.ReadFile(graph)
	if err != nil {
		return Simulation{}, err
	}
	simulation.Dot, err = os.ReadFile(dot)
	if err != nil {
		return Simulation{}, err
	}
	return simulation, nil
}

func (run Runner) RenderGraph(ctx context.Context, dot []byte) ([]byte, error) {
	return run(ctx, false, "dot", []string{"-Tsvg"}, string(dot))
}
