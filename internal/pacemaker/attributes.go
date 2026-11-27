// Package pacemaker wraps the native Pacemaker command-line tools.
package pacemaker

import "context"

// Runner executes commands with the environment and credentials chosen by the caller.
type Runner func(context.Context, string, []string, string) ([]byte, error)

// ClusterOptions lists the available cluster properties as XML.
func (run Runner) ClusterOptions(ctx context.Context) ([]byte, error) {
	return run(ctx, "crm_attribute", []string{"--list-options=cluster", "--all", "--output-as=xml"}, "")
}

// AttributeMutation describes one crm_attribute update or deletion.
type AttributeMutation struct {
	Name string
	Args []string
}

// ClusterAttribute prepares a configuration change. An empty value deletes the attribute.
func ClusterAttribute(section, set, name, value string) AttributeMutation {
	args := []string{"--type", section, "--set-name", set, "--name", name}
	if value == "" {
		args = append(args, "--delete")
	} else {
		args = append(args, "--update", value)
	}
	return AttributeMutation{Name: "crm_attribute", Args: args}
}

// ApplyAttribute executes a prepared attribute mutation.
func (run Runner) ApplyAttribute(ctx context.Context, mutation AttributeMutation) error {
	_, err := run(ctx, mutation.Name, mutation.Args, "")
	return err
}

// UpdateNodeAttribute sets a node attribute in the selected CIB.
func (run Runner) UpdateNodeAttribute(ctx context.Context, node, name, value string) error {
	return run.ApplyAttribute(ctx, AttributeMutation{
		Name: "crm_attribute",
		Args: []string{"--type", "nodes", "--node", node, "--name", name, "--update", value},
	})
}
