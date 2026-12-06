"""Invocation strategy determination.

Decides whether to invoke a plugin via Skill() (simple) or Task() (agent-based).
"""

from typing import Dict, Literal

InvocationMethod = Literal["skill", "agent"]

# Constants
DEFAULT_MODEL = "sonnet"
DEFAULT_SKILL_SUFFIX = "default"


class InvocationStrategy:
    """Determine how to invoke a plugin (Skill vs Task)."""

    def determine_strategy(
        self,
        plugin: Dict,
        step: Dict
    ) -> InvocationMethod:
        """
        Determine invocation strategy for a plugin.

        Args:
            plugin: Plugin metadata from discovery
            step: DPO step metadata

        Returns:
            "skill" or "agent"

        Strategy:
        - Choose "agent" if:
          1. Plugin has orchestration.agent_delegation = true
          2. Plugin category is 'execution' or 'quality' (and delegation not false)
        - Choose "skill" otherwise
        """
        # Check explicit preference
        orchestration = plugin.get('orchestration', {})
        agent_delegation = orchestration.get('agent_delegation')

        if agent_delegation is True:
            return "agent"
        elif agent_delegation is False:
            return "skill"

        # Ensure categories are populated before checking
        categories = plugin.get('categories', [])
        if not categories:
            try:
                from .plugin_categorizer import PluginCategorizer
            except ImportError:
                from plugin_categorizer import PluginCategorizer
            categories = PluginCategorizer().categorize_plugin(plugin)
            plugin = {**plugin, "categories": categories}  # non-mutating merge

        # Check plugin categories (only if no explicit delegation setting)
        if 'execution' in categories or 'quality' in categories:
            return "agent"

        # Default to skill
        return "skill"

    def get_invocation_details(
        self,
        plugin: Dict,
        method: InvocationMethod
    ) -> Dict:
        """
        Get invocation details for a plugin.

        Args:
            plugin: Plugin metadata
            method: "skill" or "agent"

        Returns:
            For "skill": {"skill": "plugin:skill-name"}
            For "agent": {"agent_type": "agent-name", "model": "sonnet"}
        """
        if method == "skill":
            # Get first available command
            commands = plugin.get('commands', [])
            if commands:
                skill_name = commands[0].get('name', f"{plugin['name']}:{DEFAULT_SKILL_SUFFIX}")
            else:
                skill_name = f"{plugin['name']}:{DEFAULT_SKILL_SUFFIX}"

            return {"skill": skill_name}

        elif method == "agent":
            # Get first available agent
            agents = plugin.get('agents', [])
            if agents:
                agent_name = agents[0].get('name')
                agent_model = agents[0].get('model', DEFAULT_MODEL)
            else:
                # Fallback: use plugin name as agent type
                agent_name = plugin['name']
                agent_model = DEFAULT_MODEL

            return {
                "agent_type": agent_name,
                "model": agent_model
            }
