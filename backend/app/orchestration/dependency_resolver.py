from app.orchestration.state import PlannedTask, TaskStatus


def validate_no_cycles(tasks: dict[str, PlannedTask]) -> None:
    """Raises ValueError if the task dependency graph contains a cycle."""
    visited: set[str] = set()
    in_stack: set[str] = set()

    def dfs(task_id: str) -> None:
        if task_id in in_stack:
            raise ValueError(f"Dependency cycle detected involving task '{task_id}'.")
        if task_id in visited:
            return
        in_stack.add(task_id)
        for dep_id in tasks[task_id].dependencies:
            if dep_id not in tasks:
                raise ValueError(f"Task '{task_id}' references unknown dependency '{dep_id}'.")
            dfs(dep_id)
        in_stack.remove(task_id)
        visited.add(task_id)

    for tid in tasks:
        dfs(tid)


def get_ready_task_ids(tasks: dict[str, PlannedTask]) -> list[str]:
    """Returns IDs of pending tasks whose dependencies have all completed."""
    ready: list[str] = []
    for task_id, task in tasks.items():
        if task.status != TaskStatus.PENDING:
            continue
        deps_satisfied = all(
            tasks[dep_id].status == TaskStatus.COMPLETED for dep_id in task.dependencies
        )
        if deps_satisfied:
            ready.append(task_id)
    ready.sort(key=lambda tid: (tasks[tid].priority, tid))
    return ready


def mark_blocked_tasks(tasks: dict[str, PlannedTask]) -> list[str]:
    """Marks pending tasks as blocked if any upstream dependency failed or was blocked."""
    newly_blocked: list[str] = []
    changed = True
    while changed:
        changed = False
        for task_id, task in tasks.items():
            if task.status != TaskStatus.PENDING:
                continue
            if any(
                tasks[dep_id].status in (TaskStatus.FAILED, TaskStatus.BLOCKED, TaskStatus.SKIPPED)
                for dep_id in task.dependencies
            ):
                task.status = TaskStatus.BLOCKED
                newly_blocked.append(task_id)
                changed = True
    return newly_blocked
