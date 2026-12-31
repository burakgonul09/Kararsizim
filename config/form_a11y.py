class ErrorAriaMixin:
    """Marks invalid fields with aria-invalid and links them to their error list.

    Templates render the error list with id="<field auto_id>-errors" so screen
    readers read the error together with the field.
    """

    def full_clean(self):
        super().full_clean()
        if not self.is_bound:
            return
        for name in self._errors or {}:
            field = self.fields.get(name)
            if field is None:
                continue
            auto_id = self[name].auto_id
            field.widget.attrs["aria-invalid"] = "true"
            if auto_id:
                field.widget.attrs["aria-describedby"] = f"{auto_id}-errors"
