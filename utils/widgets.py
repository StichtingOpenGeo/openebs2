from django import forms


class ToggleButtons(forms.widgets.ChoiceWidget):
    """Radio choices rendered as a Bootstrap 5 button group.

    Subclasses ChoiceWidget rather than RadioSelect on purpose: crispy-forms renders a RadioSelect
    with its own form-check template, so it would never reach this one.
    """
    input_type = 'radio'
    template_name = 'widgets/toggle_buttons.html'

    def id_for_label(self, id_, index=None):
        return id_

    def format_value(self, value):
        # Leave every button unpressed when there is no value, instead of pressing the empty choice
        if value is None:
            return []
        return super().format_value(value)

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        # Django gives each ungrouped choice its own optgroup, so number the buttons across all of them
        options = (option for _, group, _ in context['widget']['optgroups'] for option in group)
        for number, option in enumerate(options, start=1):
            option['number'] = number
        return context


class TimeInput(forms.TimeInput):
    input_type = 'time'
