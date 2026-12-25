from solidus.explanations.ports.facade import Entry

BREAKDOWN_ENTRIES: dict[str, Entry] = {
    "segments": Entry(
        label="Segments",
        what="Revenue split by segment, meaning the parts of the business that management runs and reports "
        "separately.",
        why_it_matters="It shows which parts of the business bring in the money and which are moving.",
        watch_out="Management draws the segments and can redraw them, which breaks comparison across years.",
    ),
    "regions": Entry(
        label="Regions",
        what="Revenue split by the part of the world where it was earned.",
        why_it_matters="It shows how much the business depends on each place.",
        watch_out="Companies differ in whether a sale is placed by the customer's location or the seller's.",
    ),
    "products": Entry(
        label="Products",
        what="Revenue split by what was sold, such as kinds of goods or services.",
        why_it_matters="It shows which offerings the business depends on.",
        watch_out="The company chooses the groupings and can change them.",
    ),
    "channels": Entry(
        label="Sales channels",
        what="Revenue split by the route through which customers bought, such as the company's own stores or "
        "other retailers.",
        why_it_matters="It shows how the business reaches its buyers and how much it relies on others to sell.",
        watch_out="Each company names and draws its channels its own way.",
    ),
}

SOURCE_ENTRIES: dict[str, Entry] = {
    "text_figure": Entry(
        label="Figure quoted from a document",
        what="A number recorded from the wording of a document, such as guidance in a results announcement.",
        why_it_matters="It brings in facts and promises that the financial statements do not carry.",
        watch_out="The company chooses how to define it, and the definition may change between documents.",
    ),
    "kpi": Entry(
        label="Key performance indicator",
        what="A measure of how the business is doing, such as stores open or paying members, usually chosen and "
        "defined by the company.",
        why_it_matters="It shows the activity that drives revenue before it reaches the statements.",
        watch_out="Accounting rules do not define it, so it can be redefined or dropped.",
    ),
    "projection": Entry(
        label="Projected figure",
        what="A value for a future year, worked out from assumptions rather than reported by the company.",
        why_it_matters="It shows what the assumptions would mean if they held.",
        watch_out="It is only as sound as the assumptions behind it.",
    ),
}

PANEL_TYPE_ENTRIES: dict[str, Entry] = {
    "line": Entry(
        label="Line chart",
        what="A chart that joins the value of each period with a line, one line for each figure.",
        why_it_matters="It shows the direction of a figure and how steadily it moves.",
    ),
    "bar": Entry(
        label="Bar chart",
        what="A chart that draws the value of each period as a bar, side by side or stacked.",
        why_it_matters="It shows the size of amounts and how they compare between periods.",
    ),
    "bar_line": Entry(
        label="Bar and line chart",
        what="A chart that draws some figures as bars and others as lines over the same periods.",
        why_it_matters="It lets amounts be read together with the rates that go with them.",
        watch_out="Bars and lines can use different scales, so their heights do not compare.",
    ),
    "table": Entry(
        label="Table",
        what="Figures laid out in rows, with one column for each period.",
        why_it_matters="It shows the exact values that a chart only suggests.",
    ),
    "figure": Entry(
        label="Single figure",
        what="One figure shown on its own, as a number.",
        why_it_matters="It puts a value the reader looks for often where it can be seen at once.",
        watch_out="One value says nothing about how it has moved.",
    ),
    "assumption_actual": Entry(
        label="Assumed against reported",
        what="A chart that sets what a projection assumed beside what the company later reported.",
        why_it_matters="It shows whether the projection is holding up.",
    ),
    "built_table": Entry(
        label="Standard table",
        what="A table that the service builds in a fixed layout, such as a financial statement.",
        why_it_matters="It gives the same view of every company, with the same rows and rules.",
    ),
}

JUDGMENT_LEVEL_ENTRIES: dict[str, Entry] = {
    "fine": Entry(
        label="Fine",
        what="The agent that reviewed this item found nothing in it that calls for follow-up.",
        why_it_matters="It lets the reader spend attention on the items that were flagged.",
        watch_out="It is an agent's opinion of what it read, not a fact about the company.",
    ),
    "watch": Entry(
        label="Watch",
        what="The agent that reviewed this item found something to keep an eye on in later reports.",
        why_it_matters="It points to what could change the reading of the business.",
        watch_out="It is an agent's opinion, so read the reasons beside it.",
    ),
    "concern": Entry(
        label="Concern",
        what="The agent that reviewed this item found something that counts against the business as it stands.",
        why_it_matters="It points to a problem that deserves attention before relying on the other figures.",
        watch_out="It is an agent's opinion, so read the reasons beside it.",
    ),
}

STATUS_ENTRIES: dict[str, Entry] = {
    "resolved": Entry(
        label="Found",
        what="The service found the value directly in a source and uses it unchanged.",
        why_it_matters="It tells the reader that no calculation by the service stands behind the value.",
    ),
    "computed": Entry(
        label="Computed",
        what="The service worked out the value by combining or adjusting other values, such as restating a share "
        "count after a share split.",
        why_it_matters="It tells the reader that the value rests on the service's calculation.",
    ),
    "unmapped": Entry(
        label="No source",
        what="The service has no value, because it found no source for this figure or lacks something needed to "
        "work it out.",
        why_it_matters="An empty value here is a gap in the data and says nothing about the company.",
    ),
    "mismatch": Entry(
        label="Does not match",
        what="The value the service found disagrees with the statement the company filed, so it is left empty.",
        why_it_matters="It keeps a doubtful number from being read as fact.",
    ),
    "not_reported": Entry(
        label="Not reported",
        what="The company's statements have no such line, so there is no value.",
        why_it_matters="An empty value here is a fact about the company and not a gap in the data.",
    ),
    "projected": Entry(
        label="Projected",
        what="The value belongs to a future year and comes from a projection's assumptions.",
        why_it_matters="It keeps expectations apart from what the company has reported.",
    ),
    "ahead": Entry(
        label="Ahead",
        what="The reported result is better than the projection assumed, by more than the allowed margin.",
        why_it_matters="It shows where the business is outrunning what was expected of it.",
    ),
    "on_track": Entry(
        label="On track",
        what="The reported result is within the allowed margin of what the projection assumed.",
        why_it_matters="It shows that this assumption is holding so far.",
    ),
    "behind": Entry(
        label="Behind",
        what="The reported result is worse than the projection assumed, by more than the allowed margin.",
        why_it_matters="It shows where the projection may be expecting too much.",
    ),
    "no_data": Entry(
        label="No data",
        what="There is nothing reported yet that the assumption can be compared with.",
        why_it_matters="It means the assumption is untested, which is different from holding.",
    ),
    "needs_renewal": Entry(
        label="Needs renewal",
        what="A newer report from the company has arrived since this text was written.",
        why_it_matters="It warns that the text may describe a situation that has since changed.",
    ),
}
