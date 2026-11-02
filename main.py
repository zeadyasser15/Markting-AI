import typer
from rich.console import Console
from rich.panel import Panel

from datetime import datetime
from core.scheduler import start_scheduler

import subprocess
import tempfile
import os

from rich.prompt import Prompt
from ai.content_generator import ContentGenerator
from storage.database import initialize_database, save_post
from storage.database import save_brand, get_all_brands
from storage.database import save_product, get_all_products
from storage.database import get_product
from storage.database import update_post_status
from storage.database import update_campaign_status
from storage.database import link_post_to_campaign
from storage.database import (
    save_campaign,
    update_campaign,
    get_all_campaigns,
    get_campaign,
    get_campaign_posts
)

app = typer.Typer(
    invoke_without_command=False,
    no_args_is_help=True
)

console = Console()



@app.command()
def generate(
    product_id: int = typer.Option(..., prompt=True),
    platform: str = typer.Option("LinkedIn"),
    audience: str = typer.Option(..., prompt=True),
    tone: str = typer.Option("Professional"),
    language: str = typer.Option("English"),
    goal: str = typer.Option("Engagement"),
    variations: int = typer.Option(3, min=1, max=5),
):
    try:
        product_data = get_product(product_id)

        if not product_data:
            console.print(
                f"[red]Product ID {product_id} not found.[/]"
            )
            raise typer.Exit(code=1)

        (
            db_product_id,
            product_name,
            features,
            price,
            offer,
            brand_name,
            brand_description
        ) = product_data

        generator = ContentGenerator()

        with console.status("[bold green]Generating content..."):
            post = generator.generate_post(
                product=product_name,
                platform=platform,
                audience=audience,
                tone=tone,
                language=language,
                goal=goal,
                brand_name=brand_name,
                brand_description=brand_description,
                product_features=features or "",
                price=price or "",
                offer=offer or "",
                variations=variations
            )

        post_id = save_post(
            product=product_name,
            platform=platform,
            audience=audience,
            tone=tone,
            language=language,
            goal=goal,
            content=post
        )

        console.print(
            Panel(
                post,
                title=f"Generated Posts | {brand_name} - {product_name}"
            )
        )

        console.print(
            f"[green]Post saved successfully. ID: {post_id}[/]"
        )

    except typer.Exit:
        raise

    except Exception as error:
        console.print(f"[bold red]Error:[/] {error}")
        raise typer.Exit(code=1)


@app.command("list-posts")
def list_posts():
    from storage.database import get_all_posts

    posts = get_all_posts()

    if not posts:
        console.print("[yellow]No posts found.[/]")
        return

    for post in posts:
        (
            post_id,
            product,
            platform,
            content,
            approval_status,
            created_at
        ) = post

        status_colors = {
            "Pending": "yellow",
            "Approved": "green",
            "Rejected": "red"
        }

        color = status_colors.get(approval_status, "white")

        console.print(
            Panel(
                content,
                title=f"ID: {post_id} | {product} | {platform}",
                subtitle=f"[{color}]Status: {approval_status}[/] | {created_at}"
            )
         )


@app.command("delete-post")
def delete_post(post_id: int = typer.Argument(...)):
    from storage.database import delete_post as remove_post

    if remove_post(post_id):
        console.print(f"[green]Post {post_id} deleted successfully.[/]")
    else:
        console.print(f"[red]Post {post_id} not found.[/]")


@app.command("add-brand")
def add_brand(
    name: str = typer.Option(..., prompt=True),
    description: str = typer.Option("", prompt=True)
):
    try:
        brand_id = save_brand(name, description)

        console.print(
            f"[green]Brand saved successfully. ID: {brand_id}[/]"
        )

    except Exception as error:
        console.print(f"[red]Error: {error}[/]")
        raise typer.Exit(code=1)


@app.command("list-brands")
def list_brands():
    brands = get_all_brands()

    if not brands:
        console.print("[yellow]No brands found.[/]")
        return

    for brand_id, name, description, created_at in brands:
        console.print(
            Panel(
                description or "No description",
                title=f"ID: {brand_id} | {name}",
                subtitle=str(created_at)
            )
        )


@app.command("add-product")
def add_product(
    brand_id: int = typer.Option(..., prompt=True),
    name: str = typer.Option(..., prompt=True),
    features: str = typer.Option(""),
    price: str = typer.Option(""),
    offer: str = typer.Option("")
):
    try:
        product_id = save_product(
            brand_id=brand_id,
            name=name,
            features=features,
            price=price,
            offer=offer
        )

        console.print(
            f"[green]Product saved successfully. ID: {product_id}[/]"
        )

    except Exception as error:
        console.print(f"[red]Error: {error}[/]")
        raise typer.Exit(code=1)


@app.command("list-products")
def list_products():
    products = get_all_products()

    if not products:
        console.print("[yellow]No products found.[/]")
        return

    for product in products:
        product_id, name, brand, features, price, offer = product

        details = (
            f"Features: {features or 'Not provided'}\n"
            f"Price: {price or 'Not provided'}\n"
            f"Offer: {offer or 'Not provided'}"
        )

        console.print(
            Panel(
                details,
                title=f"ID: {product_id} | {name} | {brand}"
            )
        )


@app.command("add-campaign")
def add_campaign(
    name: str = typer.Option(..., prompt=True),
    brand_id: int = typer.Option(..., prompt=True),
    product_id: int = typer.Option(None),
    goal: str = typer.Option("Engagement"),
    audience: str = typer.Option(""),
    budget: float = typer.Option(0.0),
    start_date: str = typer.Option(""),
    end_date: str = typer.Option(""),
    start_time: str = typer.Option(""),
    end_time: str = typer.Option("")
):
    try:
        for field, value in [
            ("Start date", start_date),
            ("End date", end_date)
        ]:
            if value:
                datetime.strptime(value, "%Y-%m-%d")

        for field, value in [
            ("Start time", start_time),
            ("End time", end_time)
        ]:
            if value:
                datetime.strptime(value, "%H:%M")

        schedule = (start_date, start_time, end_date, end_time)
        if any(schedule) and not all(schedule):
            raise ValueError(
                "Provide all four schedule values or leave all four empty"
            )

        if start_date and end_date and start_date > end_date:
            raise ValueError("End date cannot be before start date")

        if (
            start_date == end_date
            and start_time
            and end_time
            and start_time >= end_time
        ):
            raise ValueError(
                "End time must be later than start time on the same date"
            )

        campaign_id = save_campaign(
            name=name,
            brand_id=brand_id,
            product_id=product_id,
            goal=goal,
            audience=audience,
            budget=budget,
            start_date=start_date or None,
            end_date=end_date or None,
            start_time=start_time or None,
            end_time=end_time or None
        )

        console.print(
            f"[green]Campaign created successfully. ID: {campaign_id}[/]"
        )

    except ValueError as error:
        console.print(f"[red]Invalid campaign schedule: {error}[/]")
        raise typer.Exit(code=1)

    except Exception as error:
        console.print(f"[red]Error: {error}[/]")
        raise typer.Exit(code=1)

@app.command("list-campaigns")
def list_campaigns():
    campaigns = get_all_campaigns()

    if not campaigns:
        console.print("[yellow]No campaigns found.[/]")
        return

    for campaign in campaigns:
        (
            campaign_id,
            name,
            brand,
            goal,
            status,
            budget,
            start_date,
            end_date,
            start_time,
            end_time
        ) = campaign

        start = (
            f"{start_date} {start_time or ''}".strip()
            if start_date else "Not specified"
        )

        end = (
            f"{end_date} {end_time or ''}".strip()
            if end_date else "Not specified"
        )

        details = (
            f"Goal: {goal or 'Not specified'}\n"
            f"Budget: {budget}\n"
            f"Start: {start}\n"
            f"End: {end}"
        )

        console.print(
            Panel(
                details,
                title=f"ID: {campaign_id} | {name} | {brand}",
                subtitle=f"Status: {status}"
            )
        )

@app.command("campaign-details")
def campaign_details(
    campaign_id: int = typer.Argument(...)
):
    campaign = get_campaign(campaign_id)

    if not campaign:
        console.print("[red]Campaign not found.[/]")
        return

    posts = get_campaign_posts(campaign_id)

    console.print(
        Panel(
            f"Name: {campaign[1]}\n"
            f"Brand ID: {campaign[2]}\n"
            f"Goal: {campaign[4]}\n"
            f"Audience: {campaign[5]}\n"
            f"Budget: {campaign[6]}\n"
            f"Status: {campaign[9]}",
            title=f"Campaign #{campaign_id}"
        )
    )

    if not posts:
        console.print("[yellow]No posts linked to this campaign.[/]")
        return

    for post in posts:
        post_id, product, platform, content, created_at = post

        console.print(
            Panel(
                content,
                title=f"Post #{post_id} | {product} | {platform}"
            )
        )


@app.command("edit-campaign")
def edit_campaign(
    campaign_id: int = typer.Argument(...)
):
    campaign = get_campaign(campaign_id)

    if not campaign:
        console.print("[red]Campaign not found.[/]")
        raise typer.Exit(code=1)

    console.print(
        Panel(
            f"Editing campaign: {campaign[1]}",
            title=f"Campaign #{campaign_id}"
        )
    )
    console.print("[dim]Press Enter to keep the current value. Use '-' to clear optional fields.[/]")

    try:
        name = Prompt.ask("Campaign name", default=campaign[1])
        brand_id = int(Prompt.ask("Brand ID", default=str(campaign[2])))

        product_default = "" if campaign[3] is None else str(campaign[3])
        product_value = Prompt.ask(
            "Product ID (- to clear)",
            default=product_default
        ).strip()
        product_id = None if product_value in ("", "-") else int(product_value)

        goal = Prompt.ask("Campaign goal", default=campaign[4] or "")
        audience = Prompt.ask("Target audience", default=campaign[5] or "")
        budget = float(Prompt.ask("Budget", default=str(campaign[6] or 0)))

        def ask_optional(label, current):
            default = "" if current is None else str(current)
            value = Prompt.ask(f"{label} (- to clear)", default=default).strip()
            return None if value in ("", "-") else value

        start_date = ask_optional("Start date (YYYY-MM-DD)", campaign[7])
        end_date = ask_optional("End date (YYYY-MM-DD)", campaign[8])
        start_time = ask_optional("Start time (HH:MM)", campaign[11])
        end_time = ask_optional("End time (HH:MM)", campaign[12])

        if not name.strip():
            raise ValueError("Campaign name cannot be empty")
        if brand_id <= 0:
            raise ValueError("Brand ID must be a positive integer")
        if product_id is not None and product_id <= 0:
            raise ValueError("Product ID must be a positive integer")
        if budget < 0:
            raise ValueError("Budget cannot be negative")

        schedule = (start_date, start_time, end_date, end_time)
        if any(schedule) and not all(schedule):
            raise ValueError(
                "Provide all four schedule values, or clear all four using '-'"
            )

        if all(schedule):
            start_at = datetime.strptime(
                f"{start_date} {start_time}", "%Y-%m-%d %H:%M"
            )
            end_at = datetime.strptime(
                f"{end_date} {end_time}", "%Y-%m-%d %H:%M"
            )
            if end_at <= start_at:
                raise ValueError("End date/time must be after start date/time")

        updated = update_campaign(
            campaign_id=campaign_id,
            name=name.strip(),
            brand_id=brand_id,
            product_id=product_id,
            goal=goal,
            audience=audience,
            budget=budget,
            start_date=start_date,
            end_date=end_date,
            start_time=start_time,
            end_time=end_time
        )

        if updated:
            console.print(f"[green]Campaign {campaign_id} updated successfully.[/]")
            console.print("[cyan]The scheduler will detect schedule changes during its next sync.[/]")
        else:
            console.print("[yellow]No campaign was updated.[/]")

    except ValueError as error:
        console.print(f"[red]Invalid input: {error}[/]")
        raise typer.Exit(code=1)
    except Exception as error:
        console.print(f"[red]Campaign update failed: {error}[/]")
        raise typer.Exit(code=1)


@app.command("link-post")
def link_post(
    campaign_id: int = typer.Option(..., prompt=True),
    post_id: int = typer.Option(..., prompt=True)
):
    try:
        linked = link_post_to_campaign(
            campaign_id=campaign_id,
            post_id=post_id
        )

        if linked:
            console.print(
                f"[green]Post {post_id} linked to campaign {campaign_id}.[/]"
            )
        else:
            console.print(
                "[yellow]This post is already linked to the campaign.[/]"
            )

    except Exception as error:
        console.print(f"[red]Error: {error}[/]")
        raise typer.Exit(code=1)

@app.command("approve-post")
def approve_post(
    post_id: int = typer.Option(..., prompt=True)
):
    try:
        updated = update_post_status(post_id, "Approved")

        if updated:
            console.print(
                f"[green]Post {post_id} approved successfully.[/]"
            )
        else:
            console.print("[red]Post not found.[/]")

    except Exception as error:
        console.print(f"[red]Error: {error}[/]")
        raise typer.Exit(code=1)
        
@app.command("reject-post")
def reject_post(
    post_id: int = typer.Option(..., prompt=True)
):
    try:
        updated = update_post_status(post_id, "Rejected")

        if updated:
            console.print(
                f"[yellow]Post {post_id} rejected.[/]"
            )
        else:
            console.print("[red]Post not found.[/]")

    except Exception as error:
        console.print(f"[red]Error: {error}[/]")
        raise typer.Exit(code=1)

@app.command("list-pending")
def list_pending():
    from storage.database import get_pending_posts

    posts = get_pending_posts()

    if not posts:
        console.print("[green]No pending posts.[/]")
        return

    for post in posts:
        post_id, product, platform, content, created_at = post

        console.print(
            Panel(
                content,
                title=f"ID: {post_id} | {product} | {platform}",
                subtitle=f"[yellow]Pending[/] | {created_at}"
            )
        )

@app.command("edit-post")
def edit_post(
    post_id: int = typer.Option(..., prompt=True)
):
    from storage.database import get_all_posts, update_post

    posts = get_all_posts()

    selected_post = next(
        (post for post in posts if post[0] == post_id),
        None
    )

    if not selected_post:
        console.print("[red]Post not found.[/]")
        raise typer.Exit(code=1)

    original_content = selected_post[3]

    console.print(
        Panel(
            original_content,
            title=f"Editing Post #{post_id}"
        )
    )

    try:
        with tempfile.NamedTemporaryFile(
            mode="w+",
            suffix=".txt",
            encoding="utf-8",
            delete=False
        ) as temp_file:
            temp_file.write(original_content)
            temp_path = temp_file.name

        editor = os.environ.get("EDITOR", "nano")

        result = subprocess.run([editor, temp_path])

        if result.returncode != 0:
            console.print("[red]Editor exited with an error.[/]")
            return

        with open(temp_path, "r", encoding="utf-8") as file:
            new_content = file.read()

        if not new_content.strip():
            console.print("[red]Content cannot be empty.[/]")
            return

        if new_content == original_content:
            console.print("[yellow]No changes detected.[/]")
            return

        updated = update_post(post_id, new_content.strip())

        if updated:
            console.print(
                f"[green]Post {post_id} updated. Status reset to Pending.[/]"
            )
        else:
            console.print("[red]Update failed.[/]")

    except Exception as error:
        console.print(f"[red]Error: {error}[/]")
        raise typer.Exit(code=1)

    finally:
        if "temp_path" in locals() and os.path.exists(temp_path):
            os.remove(temp_path)
        

@app.command("set-campaign-status")
def set_campaign_status(
    campaign_id: int = typer.Option(..., prompt=True),
    status: str = typer.Option(..., prompt=True)
):
    try:
        updated = update_campaign_status(
            campaign_id,
            status
        )

        if updated:
            console.print(
                f"[green]Campaign {campaign_id} status updated to {status}.[/]"
            )
        else:
            console.print("[red]Campaign not found.[/]")

    except ValueError as error:
        console.print(f"[yellow]{error}[/]")
        raise typer.Exit(code=1)

    except Exception as error:
        console.print(f"[red]Error: {error}[/]")
        raise typer.Exit(code=1)


@app.command("campaign-dashboard")
def campaign_dashboard(
    campaign_id: int = typer.Argument(...)
):
    from storage.database import get_campaign_statistics
    from rich.table import Table

    stats = get_campaign_statistics(campaign_id)

    if not stats:
        console.print("[red]Campaign not found.[/]")
        raise typer.Exit(code=1)

    total = stats["total"]
    approved = stats["approved"]
    pending = stats["pending"]
    rejected = stats["rejected"]

    progress = (approved / total * 100) if total else 0
    ready = total > 0 and approved == total

    table = Table(title=f"Campaign Dashboard #{campaign_id}")

    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Campaign", stats["name"])
    table.add_row("Brand", stats["brand"])
    table.add_row("Status", stats["status"])
    table.add_row("Budget", f"{stats['budget']:.2f} EGP")
    table.add_row("Total Posts", str(total))
    table.add_row("Approved", str(approved))
    table.add_row("Pending", str(pending))
    table.add_row("Rejected", str(rejected))
    table.add_row("Approval Progress", f"{progress:.1f}%")

    console.print(table)

    if ready:
        console.print("[bold green]Publishing Readiness: READY[/]")
    else:
        console.print("[bold yellow]Publishing Readiness: NOT READY[/]")
        
@app.command("resume-campaign")
def resume_campaign(
    campaign_id: int = typer.Option(..., prompt=True)
):
    try:
        updated = update_campaign_status(campaign_id, "Active")

        if updated:
            console.print(
                f"[bold green]Campaign {campaign_id} resumed successfully.[/]"
            )
        else:
            console.print("[red]Campaign not found.[/]")

    except ValueError as error:
        console.print(f"[bold red]Cannot resume campaign:[/] {error}")      

@app.command("run-scheduler")
def run_scheduler():
    console.print(
        "[bold green]Starting Campaign Scheduler...[/]"
    )

    try:
        start_scheduler()

    except KeyboardInterrupt:
        console.print("\n[yellow]Scheduler stopped by user.[/]")

    except Exception as error:
        console.print(f"[bold red]Scheduler error: {error}[/]")
        raise typer.Exit(code=1)

        
@app.callback()
def main():
    """AI Marketing Agent CLI"""
    pass


initialize_database()

if __name__ == "__main__":
    app()
