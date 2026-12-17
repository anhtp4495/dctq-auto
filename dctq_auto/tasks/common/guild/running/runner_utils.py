"""Các hàm dùng chung cho Guild Runner."""

from dctq_auto.tasks.common.poller import BasePoller

_POLL_TIMEOUT_SECONDS = 60


def _build_poller_context(poller, context, templates=None, template_names=None):
    poller_context = {
        "worker": context["worker"],
        "account": context["account"],
        "device": context["device"],
        "log": context["log"],
        "label": poller.category_key,
        "process_id": getattr(context["worker"], "_current_process_ids", {}).get(
            poller.step_id
        ),
    }
    if templates is not None:
        poller_context["templates"] = templates
    if template_names is not None:
        poller_context["template_names"] = template_names
    return poller_context


def _observe_poller(poller, context, templates, template_names, state=None):
    poller_context = _build_poller_context(
        poller, context, templates, template_names
    )
    if state is not None:
        poller_context["state"] = state
    return poller.poll(poller_context)
