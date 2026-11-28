"""Logger colorido usando Rich."""

from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich import print as rprint
from rich.markup import escape
import time

_t_start = time.monotonic()
_t_step = None

console = Console(highlight=False, emoji=True, legacy_windows=False)


def header(title: str, subtitle: str = ""):
    console.print()
    console.print(Panel(
        f"[bold cyan]{title}[/bold cyan]\n[dim]{subtitle}[/dim]" if subtitle else f"[bold cyan]{title}[/bold cyan]",
        border_style="cyan",
        padding=(0, 2),
    ))


def step(number: int, message: str):
    """Abre uma etapa e mostra quanto a etapa anterior levou."""
    global _t_step
    now = time.monotonic()
    if _t_step is not None:
        console.print(f"  [dim]⏱  etapa levou {now - _t_step:.1f}s[/dim]")
    _t_step = now
    console.print(f"\n[bold white][ {number} ][/bold white] [cyan]{message}[/cyan]")


def elapsed(label: str = "Tempo total"):
    """Fecha a última etapa e mostra o tempo total."""
    now = time.monotonic()
    if _t_step is not None:
        console.print(f"  [dim]⏱  etapa levou {now - _t_step:.1f}s[/dim]")
    console.print(f"  [bold]⏱  {label}: {now - _t_start:.1f}s[/bold]")


def info(message: str):
    console.print(f"  [dim]→[/dim]  {message}")


def success(message: str):
    console.print(f"  [bold green]✓[/bold green]  {message}")


def warning(message: str):
    console.print(f"  [bold yellow]⚠[/bold yellow]  {message}")


def error(message: str):
    console.print(f"  [bold red]✗[/bold red]  {message}")


def element_row(priority: str, el_type: str, locator: str, extra: str = ""):
    icons = {"high": "[red]●[/red]", "medium": "[yellow]●[/yellow]", "low": "[dim]●[/dim]"}
    icon = icons.get(priority, "○")
    extra = " ".join((extra or "").split())[:60]   # textos com quebra de linha bagunçavam o log
    console.print(f"  {icon}  [dim]{el_type:10}[/dim]  {escape(locator)}  [dim]{escape(extra)}[/dim]")


def divider(label: str = ""):
    if label:
        console.rule(f"[dim]{label}[/dim]")
    else:
        console.rule()
