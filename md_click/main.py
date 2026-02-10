import click
import pathlib
import importlib

md_base_template = """
# {command_name}

{description}

## Usage

```
{usage}
```

## Arguments
{arguments}

## Options
{options}

## CLI Help

```
{help}
```

"""


def _normalize_default(value):
    """Normalize default values, replacing Sentinel objects with None."""
    if value is None:
        return None
    if 'Sentinel' in type(value).__name__:
        return None
    return value


def _get_type_name(param_type):
    """Get a readable type name instead of object repr."""
    if param_type is None:
        return 'STRING'
    if hasattr(param_type, 'name'):
        return param_type.name.upper()
    return type(param_type).__name__.upper()


def recursive_help(cmd, parent=None, program_name=None):
    info_name = program_name if parent is None and program_name else cmd.name
    ctx = click.core.Context(cmd, info_name=info_name, parent=parent)

    yield {"command": cmd, "help": cmd.get_help(ctx), "parent": parent.info_name if parent else '',
           "usage": cmd.get_usage(ctx),
           "params": cmd.get_params(ctx),
           "options": cmd.collect_usage_pieces(ctx)}

    commands = getattr(cmd, 'commands', {})
    for sub in commands.values():
        for helpdct in recursive_help(sub, ctx, program_name=None):
            yield helpdct


def dump_helper(base_command, docs_dir, program_name=None):
    """Dumping help usage files from Click Help files into an md."""
    docs_path = pathlib.Path(docs_dir)
    for helpdct in recursive_help(base_command, program_name=program_name):
        command = helpdct.get("command")
        helptxt = helpdct.get("help")
        usage = helpdct.get("usage")
        parent = helpdct.get("parent", "") or ''
        options = {
            opt.name: {
                "usage": '\n'.join(opt.opts),
                "prompt": getattr(opt, "prompt", None),
                "required": getattr(opt, "required", None),
                "default": _normalize_default(getattr(opt, "default", None)),
                "help": getattr(opt, "help", None),
                "type": _get_type_name(getattr(opt, "type", None))
            }
            for opt in helpdct.get('params', []) if isinstance(opt, click.core.Option)
        }
        arguments = {
            arg.name: {
                "usage": '\n'.join(arg.opts),
                "required": arg.required,
                "default": _normalize_default(arg.default),
                "type": _get_type_name(arg.type)
            }
            for arg in helpdct.get('params', []) if isinstance(arg, click.core.Argument)
        }
        full_command = f"{str(parent) + ' ' if parent else ''}{str(command.name)}"

        md_template = md_base_template.format(
            command_name=full_command,
            description=command.help,
            usage=usage,
            options="\n".join([
                f"""
* `{opt_name}`{' (REQUIRED)' if opt.get('required') else ''}:
    * Type: {opt.get('type')}
    * Default: `{str(opt.get('default'))}`
    * Usage: `{opt.get('usage')}`
    {opt.get('help') or ''}
"""
            for opt_name, opt in options.items()

            ]),
            help=helptxt,
            arguments="\n".join([
                f"""
* `{arg_name}`{' (REQUIRED)' if arg.get('required') else ''}:
    * Type: {arg.get('type')}
    * Default: `{str(arg.get('default'))}`
    * Usage: `{arg.get('usage')}`
"""
                for arg_name, arg in arguments.items()
            ]),

        )

        if not docs_path.exists():
            # Create md file dir if needed
            docs_path.mkdir(parents=True, exist_ok=False)

        md_file_path = docs_path.joinpath(full_command.replace(' ', '-').lower() + '.md').absolute()

        # Create the file per each command
        with open(md_file_path, 'w') as md_file:
            md_file.write(md_template)

@click.group()
def cli():
    pass

@cli.command('dumps')
@click.option('--baseModule', help='The base command module path to import', required=True)
@click.option('--baseCommand', help='The base command function to import', required=True)
@click.option('--docsPath', help='The docs dir path to write the md files', required=True)
@click.option('--programName', help='The program name to use in docs (defaults to command name)', default=None)
def dumps(**kwargs):
    """
    # Click-md
    Create md files per each command, in format of `parent-command`, under the `--docsPath` directory.
    """
    base_module = kwargs.get('basemodule')
    base_command = kwargs.get('basecommand')
    docs_path = kwargs.get('docspath')
    program_name = kwargs.get('programname')

    click.secho(f'Creating a new documents from {base_module}.{base_command} into {docs_path}',
                color='green')

    try:
        # Import the module
        module_ = importlib.import_module(base_module)
    except Exception as e:
        click.echo(f'Could not find module: {base_module}. Error: {str(e)}')
        return

    try:
        # Import the base command (group of command) function inside the module
        command_ = getattr(module_, base_command)
    except:
        click.echo(f'Could not find command {base_command} on module {base_module}')
        return

    try:
        dump_helper(command_, docs_dir=docs_path, program_name=program_name)
        click.secho(f'Created docs under {docs_path}', color='green')
    except Exception as e:
        click.secho(f'Dumps command failed: {str(e)}', color='red')
        raise

    return


cli.add_command(cli)
