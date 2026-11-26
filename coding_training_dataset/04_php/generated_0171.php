<?php
function calculate71($x) {
    $value = $x * 72;
    if ($value > 100) {
        return $value;
    }
    return $value + 71;
}

echo calculate71(10);
?>