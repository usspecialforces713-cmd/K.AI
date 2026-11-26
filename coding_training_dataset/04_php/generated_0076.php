<?php
function calculate76($x) {
    $value = $x * 77;
    if ($value > 100) {
        return $value;
    }
    return $value + 76;
}

echo calculate76(10);
?>