# Chat simulator

This application simulates a chat dialog for a simple AI chat application. It uses and LLM 
for the assistant, of course, but it also uses an LLM to simulate a user. (Turns out this
latter part is pretty tricky as the models are optimized to assist, not be assisted. Honestly, 
it's kinda fun to watch.)

We use this to demonstrate various Temporal primitives that are very useful in agentic contexts.
- Continue as new for some context engineering
- Durable timers to allow us to choose the right moment to do the context engineering

# Running the app

In the terminal where you run the agent worker, set an OpenAI API key:

```
export OPENAI_API_KEY=sk...
```

Start the agent worker:

```bash
uv run python -m worker
```

Make request to the agent:

```bash
uv run python -m start_workflow
```
## Surviving outages

Because this agent uses Temporal for resilience, it will survive a whole host of different infrastructure problems. Here are just a couple:

### Network outages - using `pfctl` on a Mac

We will cause network outages with some firewall rules.

We will simulate a network outage by adding firewall rules using `pfctl`. This repository includes a `pf.rules` file that firewall
rules to block access to both the OpenAI API and the National Weather Service (NWS) APIs. The former IPs are quite stable, but for the
latter (NWS) the DNS resolution often returns different IPs. If you find the rules in the `pf.rules` file are not blocking access
to the NWS APIs, check for new IPs by running the following command:
```
dig +short api.weather.gov
```
After editing the `pf.rules` file to suit your case, you can use the following commands to set and delete the rules, and enable and disable the firewall.

To set rules
```
sudo pfctl -f pf.rules
```

To remove the rules. WARNING: this will delete all rules - you are using pfctl for real, use with caution.
```
sudo pfctl -F all
```

To see the current list of rules:
```
sudo pfctl -s rules
```

To enable the firewall
```
sudo pfctl -e
```

To enable the firewall
```
sudo pfctl -d
```

### Agent crash

You can kill the worker in the middle of running the agent and it will pick up where it left off when you restart the worker.