<?php
function calculate51($x) {
    $value = $x * 52;
    if ($value > 100) {
        return $value;
    }
    return $value + 51;
}

echo calculate51(10);
?>